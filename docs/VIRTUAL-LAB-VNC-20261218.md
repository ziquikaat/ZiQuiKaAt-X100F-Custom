# Virtual Lab view-only VNC session — 2026-12-18, MSI

User requested view of actual virtual camera while it operates. TightVNC Server was absent; implemented an independent standard RFB 3.3/3.7/3.8 compatible read-only server, not the TightVNC Server product. It captures only a freshly instantiated dedicated virtual camera window using PrintWindow with process ownership check, never falls back to desktop screen. Original Virtual Lab remains unchanged. Viewer cannot inject keys or mouse, transfer files or clipboard. Authentication required with randomly generated temporary 8-character password, not stored in project. No public connection, no firewall change, no service installed.

Loopback listener 127.0.0.1:15901 forwarded by foreground Tailscale Serve TCP 5901 only within tailnet. Session ends when demo window closes or 60 minutes expire. Closing server terminates foreground relay; no background config desired. VNC is legacy authentication and is not suitable for public internet. No Funnel enabled. Demo begins after first authenticated framebuffer and performs actual FujiOS ARM guest Fn3, preview, navigation, quick, cancel, reopen, monochrome, OK. This is not hardware display/ISP or stock firmware boot.

Self-test passed correct authentication, forced incorrect authentication rejection, 1146x824 zlib framebuffer, ignored key/pointer events, real Tk window and independent ARM guest. MSI self-probe to loopback and Tailscale port both received RFB 003.008. External TightVNC Viewer has not yet been independently verified at handoff. The original 384 files matched pre-edit checkpoint.

Launch Virtual-Lab-VNC.cmd, which prints current connection and new temporary password. Use TightVNC Viewer on Tailscale, host port syntax IP::5901. Do not publish password in repository or open firewall/router port.

- standalone/virtual_lab_vnc.py SHA256 a5a17f43d0bb3d9e1d0449734c6ae01582b97e6804d479117eb86f297fcdf9b3
- Virtual-Lab-VNC.cmd SHA256 23c846f30a1dd6ae5ab45c965072e9b8657fc0ad76b18fcefc1caea6cfaa3d79
- Checkpoint C:\Projects\ZiQuiKaAt-FujiOS-checkpoints\vnc-view-pre-edit-20261218-152730.

Stock firmware route research and SD boot remain separate; deployment BLOCKED.

Live session follow-up: an authenticated remote viewer connected and received the first framebuffer. Actual ARM guest demo completed all nine events with native results (1,2,2,2,2,0,1,2,3), ending in shooting state with virtual preset ID 7 applied. No remote input injection or hardware access. Viewer product identity not independently inspected.
