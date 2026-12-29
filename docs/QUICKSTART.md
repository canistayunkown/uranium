# First build
Follow [installation](INSTALL.md). In PowerShell, from the repository root, run

```powershell
.\Uran.cmd doctor
.\Uran.cmd new demo
.\Uran.cmd check demo
.\Uran.cmd run demo
.\Uran.cmd build demo -o demo.exe
.\demo.exe
```

The last line prints `Hello, Uranium!`. Change the quoted text in `demo/main.ur`, save as UTF-8 and run the fourth command again. The existing executable retains the old greeting until you rebuild with a fresh output name. If doctor cannot link, check `gcc --version` and the MinGW bin directory on PATH. Continue with the [tutorial](TUTORIAL.md).
