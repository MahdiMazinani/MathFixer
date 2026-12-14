/* Windows x64 launcher for the embeddable CPython layout. */
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <wchar.h>

int WINAPI wWinMain(HINSTANCE current, HINSTANCE previous, PWSTR args, int show) {
    wchar_t folder[32768], python[32768];
    const BOOL test = wcscmp(args, L"--self-test") == 0;
    wchar_t command[] = L"pythonw.exe -m mathfixer.gui";
    wchar_t check[] = L"python.exe runtime\\check.py";
    DWORD length = GetModuleFileNameW(NULL, folder, 32768);
    if (!length || length >= 32768) return 1;
    wchar_t *tail = wcsrchr(folder, L'\\');
    if (!tail || length + 24 >= 32768) return 1;
    *tail = L'\0';
    wcscpy(python, folder);
    wcscat(python, test ? L"\\runtime\\python.exe" : L"\\runtime\\pythonw.exe");

    STARTUPINFOW startup = {0};
    startup.cb = sizeof(startup);
    PROCESS_INFORMATION process = {0};
    if (!CreateProcessW(python, test ? check : command, NULL, NULL, FALSE, 0, NULL,
                        folder, &startup, &process)) {
        if (test) return 2;
        MessageBoxW(NULL, L"Extract the complete ZIP first. The runtime folder must be beside MathFixer.exe.",
                    L"MathFixer", MB_ICONERROR);
        return 2;
    }
    CloseHandle(process.hThread);
    WaitForSingleObject(process.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(process.hProcess, &code);
    CloseHandle(process.hProcess);
    if (code != 0 && !test)
        MessageBoxW(NULL, L"MathFixer could not start or closed unexpectedly. Run Check-MathFixer.cmd for details.",
                    L"MathFixer", MB_ICONERROR);
    return (int)code;
}
