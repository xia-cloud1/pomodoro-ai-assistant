# 实验9 迭代编译脚本（命令行 javac 增量编译，无需 IDEA/Maven）
# 用法：
#   .\compile.ps1 -Sources @("pomodoro-server/src/main/java/com/pomodoro/service/impl/AiAnalysisServiceImpl.java")
#   .\compile.ps1 -Sources @("...AiAnalysisServiceImpl.java","...DeepSeekClient.java") -OutDir <输出目录>
# 默认输出到运行副本 runtime-build/target/classes（覆盖旧 class，重启后端生效）。
param(
    [Parameter(Mandatory = $true)][string[]]$Sources,
    [string]$RuntimeBuild = "C:\Users\夏\Documents\deepseek-harness\default-workspace\runtime-build",
    [string]$Repo = "C:\Users\夏\Doubao\chats\2026-11-24\new-chat-2\pomodoro-ai-assistant",
    [string]$OutDir = "C:\Users\夏\Documents\deepseek-harness\default-workspace\runtime-build\target\classes",
    [string]$Jdk = "D:\develop",
    [string]$Lombok = "C:/Users/夏/.m2/repository/org/projectlombok/lombok/1.18.42/lombok-1.18.42.jar"
)
$ErrorActionPreference = "Stop"

# 1) 读取 IDEA 导出的运行 classpath（GB18030，含中文路径），统一为正斜杠
$cp = [IO.File]::ReadAllText((Join-Path $RuntimeBuild "app.argfile"),
        [Text.Encoding]::GetEncoding("GB18030")).Trim().Trim('"') -replace '\\', '/'
$cp = $cp + ";" + $Lombok

# 2) 输出目录
New-Item -ItemType Directory -Force $OutDir | Out-Null
$outF = $OutDir -replace '\\', '/'

# 3) 源文件转绝对路径 + 正斜杠 + 引号
$srcArgs = foreach ($s in $Sources) {
    $p = if ([IO.Path]::IsPathRooted($s)) { $s } else { Join-Path $Repo $s }
    '"' + (($p -replace '\\', '/')) + '"'
}

# 4) 生成 UTF-8 javac 参数文件（选项与值分行，避免分号/反斜杠转义问题）
$argFile = Join-Path $Repo ("eval\build\javac-{0}.argfile" -f ([guid]::NewGuid().ToString("N").Substring(8)))
$lines = @(
    "-encoding", "UTF-8",
    # 实验10：保留方法参数名，供 Spring MVC 解析未显式写 value 的 @RequestParam/@PathVariable
    "-parameters",
    "-cp", ('"' + $cp + '"'),
    "-processorpath", ('"' + $Lombok + '"'),
    "-processor", "lombok.launch.AnnotationProcessorHider`$AnnotationProcessor",
    "-d", ('"' + $outF + '"')
) + $srcArgs
[IO.File]::WriteAllLines($argFile, $lines, (New-Object Text.UTF8Encoding($false)))

# 5) 编译
& (Join-Path $Jdk "bin\javac.exe") "@$($argFile -replace '\\','/')"
$code = $LASTEXITCODE
Remove-Item $argFile -ErrorAction SilentlyContinue
if ($code -ne 0) { Write-Error "javac 编译失败 exit=$code"; exit $code }
Write-Host "[compile] OK -> $OutDir"
