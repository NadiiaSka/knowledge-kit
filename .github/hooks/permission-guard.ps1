$ErrorActionPreference = "Stop"

function Write-Decision([string]$decision, [string]$reason) {
    $result = @{ permissionDecision = $decision }
    if ($reason) {
        $result.permissionDecisionReason = $reason
    }
    $result | ConvertTo-Json -Compress
}

function Collect-Strings($value, [System.Collections.Generic.List[string]]$values) {
    if ($null -eq $value) {
        return
    }
    if ($value -is [string]) {
        $values.Add($value)
        return
    }
    if ($value -is [System.Collections.IDictionary]) {
        foreach ($entry in $value.GetEnumerator()) {
            Collect-Strings $entry.Value $values
        }
        return
    }
    if ($value -is [System.Management.Automation.PSCustomObject]) {
        foreach ($property in $value.PSObject.Properties) {
            Collect-Strings $property.Value $values
        }
        return
    }
    if ($value -is [System.Collections.IEnumerable]) {
        foreach ($item in $value) {
            Collect-Strings $item $values
        }
    }
}

function Collect-Paths($value, [string]$propertyName, [System.Collections.Generic.List[string]]$paths) {
    if ($null -eq $value) {
        return
    }
    $pathProperties = @("path", "file_path", "filepath", "file", "filename", "target_file")
    if ($propertyName.ToLowerInvariant() -in $pathProperties) {
        if ($value -is [string]) {
            $paths.Add($value)
        } elseif ($value -is [System.Collections.IEnumerable]) {
            foreach ($item in $value) {
                if ($item -is [string]) {
                    $paths.Add($item)
                }
            }
        }
    }
    if ($value -is [System.Collections.IDictionary]) {
        foreach ($entry in $value.GetEnumerator()) {
            Collect-Paths $entry.Value ([string]$entry.Key) $paths
        }
    } elseif ($value -is [System.Management.Automation.PSCustomObject]) {
        foreach ($property in $value.PSObject.Properties) {
            Collect-Paths $property.Value $property.Name $paths
        }
    }
}

try {
    $event = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $toolName = [string]$event.tool_name
    $toolInput = $event.tool_input
    $strings = New-Object 'System.Collections.Generic.List[string]'
    Collect-Strings $toolInput $strings
    $inputText = $strings -join "`n"
    $shellTools = @("bash", "powershell", "shell", "terminal", "runinterminal")

    if ($toolName.ToLowerInvariant() -in $shellTools) {
        if ($inputText -match '(?i)\bgit(?:\.exe)?\s+(?:-\S+\s+)*push\b') {
            Write-Decision "deny" "git push is denied by this workspace's Copilot permission hook."
            exit 0
        }
        foreach ($value in $strings) {
            if ($value.Trim() -match '^(?:python|python3)\s+-m\s+unittest$') {
                Write-Decision "allow" ""
                exit 0
            }
        }
        Write-Output "{}"
        exit 0
    }

    $editTools = @("edit", "write", "create", "apply_patch", "str_replace_editor")
    if ($toolName.ToLowerInvariant() -in $editTools) {
        $paths = New-Object 'System.Collections.Generic.List[string]'
        Collect-Paths $toolInput "" $paths
        if ($toolName.ToLowerInvariant() -eq "apply_patch") {
            foreach ($value in $strings) {
                foreach ($match in [regex]::Matches($value, '(?m)^\*\*\* (?:Add|Update|Delete|Move to):\s+(.+?)\s*$')) {
                    $paths.Add($match.Groups[1].Value)
                }
            }
        }

        if ($paths.Count -gt 0) {
            $workspaceRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
            $rootPrefix = [IO.Path]::GetFullPath($workspaceRoot).TrimEnd([IO.Path]::DirectorySeparatorChar) +
                [IO.Path]::DirectorySeparatorChar
            $allInsideWorkspace = $true
            foreach ($path in $paths) {
                if ([IO.Path]::IsPathRooted($path)) {
                    $resolvedPath = [IO.Path]::GetFullPath($path)
                } else {
                    $resolvedPath = [IO.Path]::GetFullPath((Join-Path $workspaceRoot $path))
                }
                if (-not $resolvedPath.StartsWith($rootPrefix, [StringComparison]::OrdinalIgnoreCase) -and
                    -not $resolvedPath.Equals($rootPrefix.TrimEnd([IO.Path]::DirectorySeparatorChar), [StringComparison]::OrdinalIgnoreCase)) {
                    $allInsideWorkspace = $false
                    break
                }
            }
            if ($allInsideWorkspace) {
                Write-Decision "allow" ""
                exit 0
            }
        }
    }

    Write-Output "{}"
    exit 0
} catch {
    Write-Decision "deny" "Copilot permission hook could not validate the tool request."
    exit 0
}
