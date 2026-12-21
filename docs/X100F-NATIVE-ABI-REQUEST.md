# Draft technical request ? X100F 2.12 native recipe UI

Local draft only. Not posted or sent. Do not upload proprietary firmware,
camera dumps, serials, private settings, or photos.

We have an original C recipe picker, compact read-only catalog and
verified logical active-color apply contract. ARM ET_REL object is 8,244
bytes of code plus 285 bytes of other allocatable sections and 157
unresolved relocations (zero undefined symbols). We seek a supported
X100F BODY 2.12 contribution interface, not a complete firmware image.

1. Is there a public, versioned runtime filesystem API for read-only SD
   files, file extent, bounded reads and media revocation? Boot ROM SD
   loading is not the same interface.
2. Is there a menu-only example on X100F 2.12 for adding a row, rendering
   a bounded string list, receiving button/dial events, and returning to
   shooting without forwarding the triggering OK event?
3. Is there a documented active-color read/apply/verified rollback path
   that does not write any presets, NVRAM or calibration? What are the
   actual value encodings for the named setting properties?
4. What extension memory is owned for the duration of such a menu
   session, with stack/task affinity and an explicit placement budget?
5. Is there a source-level, model-specific minimal SD-boot baseline
   with no crop/LUT/auto-memory modifications, documented normal
   stock boot, and tested recovery? Which portions have actually run
   on physical X100F 2.12?

Public documentation, mod-only source and reproducible test steps are
sufficient. No request for official firmware, boot ROM, or private backup.
