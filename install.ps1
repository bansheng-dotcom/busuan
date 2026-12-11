# 安装爻狐涂知技能到 Claude Code / Trae 的技能目录
# 用法: powershell -ExecutionPolicy Bypass -File .\install.ps1 [-Scope user|project]
param(
    [ValidateSet("user", "project")]
    [string]$Scope = "user"
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $MyInvocation.MyCommand.Path
$Src = Join-Path $Repo "爻狐涂知"
if (-not (Test-Path $Src)) { throw "未找到技能目录: $Src" }

if ($Scope -eq "user") {
    $Dest = Join-Path $env:USERPROFILE ".trae-cn\skills\yaohu-tuzhi"
} else {
    $Dest = Join-Path (Get-Location) ".claude\skills\yaohu-tuzhi"
}

New-Item -ItemType Directory -Force -Path (Split-Path $Dest) | Out-Null
if (Test-Path $Dest) {
    Write-Host "已存在，先移除旧链接/副本: $Dest"
    $item = Get-Item $Dest -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        cmd /c rmdir "$Dest"
    } else {
        Remove-Item $Dest -Recurse -Force
    }
}

# Windows 下不用 symlink（clone 后会是 12 字节文本文件），直接复制
Copy-Item $Src $Dest -Recurse -Force
Write-Host "已安装到: $Dest"
Write-Host "验证: python `"$Dest\scripts\cast.py`" xiaoliuren"
