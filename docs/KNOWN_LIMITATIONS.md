# Known limitations
- Windows x64 with MinGW is the tested target. Linux source builds remain experimental. macOS, ARM, GPUs and cross compilation lack release validation.
- No general lifetime inference for nested owners, user destructors, transferable file handles, shared atomic references, socket or lock owners, general object tracing, persistent thread-local heap or GPU allocator. Region hooks require trusted native code.
- Generic specialization is numeric. General traits, asynchronous tasks, complete networking, HTTP and JSON libraries, a public package service, full editor services and a stable native ABI remain open.
- The compiler is a release candidate. Validate generated programs before deployment.
