//! Run the authored X100F memory fixture on the upstream CPU graph in isolation.
//! Build this example in a scratch Fujimod emulator-boot crate.

use fujimod_catalog_configuration::{RunCpuBackend, RunEngine, RunInstructionRate};
use fujimod_catalog_resolution::ResolvedConfiguration;
use fujimod_emulator::board::{
    bus::{Bus, Mode},
    factory,
};
use fujimod_emulator_board_graph::{ProcessorStart, assemble_with_starts};
use fujimod_emulator_cpu::{Register, arm};
use serde::Deserialize;
use serde_json::json;
use sha2::{Digest, Sha256};
use std::{error::Error, fs, path::PathBuf};

const DRAM_BYTES: u64 = 1 << 30;
const LOW_PAGE: u64 = (DRAM_BYTES / 2) - 4096;
const HIGH_PAGE: u64 = DRAM_BYTES - 4096;

#[derive(Deserialize)]
struct Plan {
    configuration_id: String,
    board: ProbeBoard,
    images: Vec<Image>,
}

#[derive(Deserialize)]
struct ProbeBoard {
    kind: String,
    registers: Vec<Vec<(Register, u64)>>,
}

#[derive(Deserialize)]
struct Image {
    address: u64,
    file: PathBuf,
    sha256: String,
}

fn main() -> Result<(), Box<dyn Error>> {
    let path = std::env::args_os()
        .nth(1)
        .map(PathBuf::from)
        .ok_or("expected the synthetic DRAM probe plan")?;
    let plan: Plan = serde_json::from_slice(&fs::read(&path)?)?;
    if plan.configuration_id != "x100f-212" || plan.board.kind != "xpp" {
        return Err("expected the X100F 2.12 XPP probe plan".into());
    }
    let [image] = plan.images.as_slice() else {
        return Err("expected one synthetic guest image".into());
    };
    let program = fs::read(
        path.parent()
            .ok_or("plan needs a containing directory")?
            .join(&image.file),
    )?;
    if format!("{:x}", Sha256::digest(&program)) != image.sha256 {
        return Err("the synthetic guest image differs from its declared SHA-256".into());
    }

    let resolved = ResolvedConfiguration::from_records(&plan.configuration_id)?;
    let dram_bytes = resolved.dram_address_space_limit_bytes()?;
    if dram_bytes != DRAM_BYTES || resolved.reference.soc.id != "xpp" {
        return Err("the scratch catalog must declare a 1 GiB primary DRAM extent for XPP".into());
    }
    let processors = &resolved.reference.soc.processors;
    if plan.board.registers.len() != processors.len() {
        return Err("the probe must name the reset registers for both XPP cores".into());
    }
    let starts: Vec<_> = processors
        .iter()
        .zip(plan.board.registers)
        .map(|(processor, registers)| ProcessorStart {
            processor_id: processor.id.clone(),
            released: true,
            parked_until_sgi: false,
            registers,
        })
        .collect();
    let mut graph = assemble_with_starts(
        &resolved.reference,
        dram_bytes,
        RunInstructionRate {
            numerator: 1,
            denominator: 1,
        },
        None,
        RunCpuBackend::Unicorn,
        &starts,
    )?;

    // Retain the catalog's primary DRAM and its CPU views. Peripheral wiring,
    // DMA and the second physical bank belong to a full board test.
    graph.ram.retain(|region| region.base == 0);
    graph
        .mappings
        .retain(|mapping| mapping.physical < dram_bytes);
    graph.dma_mappings.clear();
    graph.decoders.clear();
    graph.peripherals.clear();
    if graph.ram.len() != 1 || graph.ram[0].size as u64 != dram_bytes {
        return Err("primary DRAM does not match the requested backing".into());
    }
    let mut board = graph.build(
        factory::Options::new(RunEngine::Unicorn),
        Bus::new(Mode::Strict),
        None,
    )?;
    board.write_memory(0, image.address, &program)?;
    board.run_for_instructions(64, 8)?;
    let mut low = [0; 4];
    let mut high = [0; 4];
    board.inspect_backing(LOW_PAGE, &mut low)?;
    board.inspect_backing(HIGH_PAGE, &mut high)?;
    let guest_result = board.read_register(0, Register::Arm32(arm::Register::R(6)))?;
    let low = u32::from_le_bytes(low);
    let high = u32::from_le_bytes(high);
    if (low, high, guest_result) != (0x125A4CA1, 0x325AB7E2, 1) {
        return Err(
            format!("DRAM readback failed: {low:#010x}, {high:#010x}, R6={guest_result}").into(),
        );
    }
    println!(
        "{}",
        json!({
            "configuration": resolved.configuration.id,
            "primary_dram_bytes": dram_bytes,
            "instructions_per_core": board.instruction_counts(),
            "low_address": format!("{LOW_PAGE:#010x}"),
            "low_value": format!("{low:#010x}"),
            "high_address": format!("{HIGH_PAGE:#010x}"),
            "high_value": format!("{high:#010x}"),
            "guest_success_register_r6": guest_result,
        })
    );
    Ok(())
}
