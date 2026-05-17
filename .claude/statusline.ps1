$input = $input | Out-String
$j = $input | ConvertFrom-Json
$dir = $j.workspace.current_dir
$model = $j.model.display_name
$remaining = $j.context_window.remaining_percentage
if ($remaining) {
    Write-Host "$dir | $model | ${remaining}% ctx"
} else {
    Write-Host "$dir | $model"
}
