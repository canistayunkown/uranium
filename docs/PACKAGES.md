# Local libraries
Create a sibling file `mathlib.ur` containing `pub fn answer()->int { return 7 }`. From the repository root run

```powershell
.\Uran.cmd new sample
Set-Location sample
..\Uran.cmd add ..\mathlib.ur
..\Uran.cmd deps
```

Replace main.ur with

```text
use mathlib
fn main() { print(mathlib.answer()) }
```

Run `..\Uran.cmd run .`. Expect 7. Edit the original library to return 9. Run `..\Uran.cmd update mathlib` to refresh the local copy and lock, then rerun. `remove mathlib` stops tracking and leaves the sibling file. Remove obsolete imports yourself. `init` initializes an existing folder.

Keep uran.json, uran.lock and vendored sources together. SHA-256 detects edits to tracked copies against a trusted lock. Review originals and metadata before updating. There is no signature verification, online registry, remote resolver or installation script. Back up before updates. Writes across multiple files are not transactional.
