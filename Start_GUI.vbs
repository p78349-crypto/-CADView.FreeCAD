Option Explicit

Dim fso, shell, env, root, pythonw, command
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
Set env = shell.Environment("PROCESS")
root = fso.GetParentFolderName(WScript.ScriptFullName)

If fso.FileExists(root & "\.venv\Scripts\pythonw.exe") Then
    pythonw = root & "\.venv\Scripts\pythonw.exe"
ElseIf fso.FileExists(root & "\python\pythonw.exe") Then
    pythonw = root & "\python\pythonw.exe"
Else
    pythonw = "pythonw.exe"
End If

env("PYTHONNOUSERSITE") = "1"
env("PYTHONUTF8") = "1"
shell.CurrentDirectory = root
command = Chr(34) & pythonw & Chr(34) & " " & Chr(34) & root & "\main.py" & Chr(34)
shell.Run command, 0, False
WScript.Quit 0
