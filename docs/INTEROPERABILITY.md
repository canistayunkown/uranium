# Native boundary
Uranium emits C11. In a custom native build define `URAN_REGION_ALLOC` and `URAN_REGION_FREE` together before including arena.h. Supply malloc-compatible byte allocation and matching release with correct alignment and lifetime. Signal failure with NULL. The compiler cannot validate external code. There is no stable foreign ABI or general safe FFI.
