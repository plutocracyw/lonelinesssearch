# update-gallery.ps1
# 自动扫描当前目录下的所有子文件夹（排除 .git、node_modules 等），
# 生成 photoFolders 数组，并直接更新 index.html 中的对应部分

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptPath

# 读取 index.html
$htmlPath = "index.html"
if (-not (Test-Path $htmlPath)) {
    Write-Host "错误：未找到 index.html，请确保在项目根目录运行此脚本。"
    exit 1
}

$content = Get-Content $htmlPath -Raw -Encoding UTF8

# 扫描所有子文件夹（排除 .git 和 node_modules）
$folders = Get-ChildItem -Directory | Where-Object { $_.Name -notin @('.git', 'node_modules') }

# 构建新的 photoFolders 数组
$newArray = "const photoFolders = ["
foreach ($f in $folders) {
    $folderName = $f.Name
    $relativePath = "/调研照片/$folderName/"
    # 获取该文件夹下的所有图片文件（支持常见格式）
    $images = Get-ChildItem -Path $f.FullName -File | Where-Object { $_.Extension -match '\.(jpg|jpeg|png|gif|bmp|webp)$' } | ForEach-Object { $_.Name }
    if ($images.Count -gt 0) {
        $imgList = '["' + ($images -join '","') + '"]'
    } else {
        $imgList = "[]"
    }
    $newArray += "`n    { name: `"$folderName`", path: `"$relativePath`", images: $imgList },"
}
$newArray = $newArray.TrimEnd(',') + "`n];"

# 使用正则替换原有的 const photoFolders = [...] 部分
$pattern = '(const photoFolders\s*=\s*\[[\s\S]*?\];)'
if ($content -match $pattern) {
    $newContent = $content -replace $pattern, $newArray
    # 写回文件
    Set-Content -Path $htmlPath -Value $newContent -Encoding UTF8 -NoNewline
    Write-Host "✅ 已成功更新 index.html 中的 photoFolders 数组！"
} else {
    Write-Host "警告：未找到 const photoFolders = [...]，请检查 index.html 格式。"
    exit 1
}