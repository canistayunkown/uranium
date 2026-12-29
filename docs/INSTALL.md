# Run Uranium from source

On Windows x64, install Python 3.10 or later with the Python launcher and an x64 MinGW-w64 GCC toolchain. Put the GCC bin directory on PATH. Open PowerShell at the repository root.

```powershell
py -3 --version
gcc --version
.\Uran.cmd doctor
```

The launcher runs `uran.py`. No Python packages are needed. The doctor command compiles and executes a small native program. If it fails, confirm that the C compiler, headers and linker belong to the same toolchain and that the temporary folder is writable.

To use `Uran` from any directory for this PowerShell session, run `$env:Path = (Get-Location).Path + ';' + $env:Path`. For a permanent setup, add the repository directory to your user PATH.

Linux support is experimental. With Python 3 and GCC installed, run `sh ./Uran doctor` or `python3 uran.py doctor`. Use the same launcher in place of `.\Uran.cmd` in the [first build](QUICKSTART.md).

## VS Code

Copy [tools/vscode](../tools/vscode) into your VS Code extensions directory under the name `local.uran-language-1.0.0-rc.1` and reload the editor. Open a `.ur` file to enable syntax highlighting.
