# Host sandbox matrix; requires private Owner Full + audit tools, not in repo.
# Stored/effective Kelvin codes 30,10,5; bypass getter at 0xC0BC18.
CASES=[(s,e) for s in (30,10,5) for e in (30,10,5)]
assert len(CASES)==9
