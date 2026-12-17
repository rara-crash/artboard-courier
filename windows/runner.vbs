' Artboard Courier: run one JSX file in the already-running Illustrator.
' Args: <jsx path> <result path>
Option Explicit
Dim jsxPath, resultPath, stream, code, ai, result
jsxPath = WScript.Arguments(0)
resultPath = WScript.Arguments(1)

Function ReadUtf8(path)
  Dim s
  Set s = CreateObject("ADODB.Stream")
  s.Type = 2 : s.Charset = "utf-8" : s.Open : s.LoadFromFile path
  ReadUtf8 = s.ReadText
  s.Close
End Function

Sub WriteUtf8(path, text)
  Dim s
  Set s = CreateObject("ADODB.Stream")
  s.Type = 2 : s.Charset = "utf-8" : s.Open
  s.WriteText text
  s.SaveToFile path, 2
  s.Close
End Sub

On Error Resume Next
code = ReadUtf8(jsxPath)
If Err.Number <> 0 Then
  WriteUtf8 resultPath, "ERROR: cannot read JSX: " & Err.Description
  WScript.Quit 1
End If
Err.Clear
Set ai = CreateObject("Illustrator.Application")
If Err.Number <> 0 Then
  WriteUtf8 resultPath, "ERROR: COM connect failed: " & Err.Description
  WScript.Quit 1
End If
Err.Clear
' 1 = aiNeverShowDebugger
result = ai.DoJavaScript(code, Array(), 1)
If Err.Number <> 0 Then
  WriteUtf8 resultPath, "ERROR: DoJavaScript failed: " & Err.Description
  WScript.Quit 1
End If
If IsEmpty(result) Or IsNull(result) Then result = ""
WriteUtf8 resultPath, CStr(result)
