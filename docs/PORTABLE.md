# Windows x64 portable build

Extract the entire ZIP into a writable directory and run **MathFixer.exe**.
Keep the runtime folder next to it. Run **Check-MathFixer.cmd** to test the
installed preview, sample DOCX, TeX and embedded Pandoc without any server.
The CLI is available as `runtime\python.exe -m mathfixer.cli`.
Word or LibreOffice is optional for DOCX PDF export. TeX PDF export requires
XeLaTeX. The standalone runtime build has no digital signature.

## Rebuilding from the repository root

This is an alternate layout to the existing Windows PyInstaller workflow. It
keeps dependencies as individual files. Run the following in a build environment
with Python 3.12. Use a fresh directory for dependencies and check distribution
notices before publishing a binary.

~~~bash
python -m pip install build ziglang==0.13.0
python -m build --wheel
mkdir deps
curl -fL https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip -o deps/python312.zip
python -m pip download --only-binary=:all: --platform win_amd64 --python-version 312 -d deps --require-hashes -r scripts/portable-requirements.txt
python -m ziglang cc -target x86_64-windows-gnu -Os -municode -Wl,--subsystem,windows -s -o dist/MathFixer.exe scripts/portable_launcher.c
python scripts/build_portable.py deps dist/word_mathfixer-2.4.0-py3-none-any.whl dist/MathFixer.exe dist/MathFixer-2.4.0-Windows-x64.zip
~~~

The Windows CI job extracts the ZIP and runs `MathFixer.exe --self-test`.
The launcher starts the bundled pythonw runtime and reports a startup error if it
fails. For native release validation, extract the archive on Windows x64, run the
included check, open both sample documents and verify the resulting DOCX in Word.
