# Create or replace the dashboard login for nginx:  powershell -File set-password.ps1 -User xez
# Writes C:\EdgeLab\edgelab.htpasswd with an {SHA} entry (what nginx on Windows accepts without apr1 tools).
param([string]$User = "xez", [string]$Password)
if (-not $Password) {
    $Password = -join ((48..57 + 65..90 + 97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
    "Generated password (shown once): $Password"
}
$sha = [System.Security.Cryptography.SHA1]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($Password))
"$User`:{SHA}$([Convert]::ToBase64String($sha))" | Set-Content -Encoding ascii "C:\EdgeLab\edgelab.htpasswd"
"Wrote C:\EdgeLab\edgelab.htpasswd for user $User. Reload nginx: nginx -s reload"
