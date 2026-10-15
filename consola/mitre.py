"""Catálogo reducido de MITRE ATT&CK (Enterprise) para el mapa de calor."""

from __future__ import annotations

TACTICAS = (
    "Reconnaissance", "Initial Access", "Execution", "Persistence", "Privilege Escalation",
    "Defense Evasion", "Credential Access", "Discovery", "Lateral Movement", "Collection",
    "Command and Control", "Exfiltration", "Impact",
)

# técnica -> (nombre, táctica principal)
TECNICAS: dict[str, tuple[str, str]] = {
    "T1595": ("Active Scanning", "Reconnaissance"),
    "T1566.001": ("Spearphishing Attachment", "Initial Access"),
    "T1566.002": ("Spearphishing Link", "Initial Access"),
    "T1133": ("External Remote Services", "Initial Access"),
    "T1190": ("Exploit Public-Facing Application", "Initial Access"),
    "T1078": ("Valid Accounts", "Initial Access"),
    "T1091": ("Replication Through Removable Media", "Initial Access"),
    "T1195": ("Supply Chain Compromise", "Initial Access"),
    "T1204.002": ("User Execution: Malicious File", "Execution"),
    "T1059.001": ("PowerShell", "Execution"),
    "T1059.003": ("Windows Command Shell", "Execution"),
    "T1047": ("WMI", "Execution"),
    "T1569.002": ("Service Execution", "Execution"),
    "T1053.005": ("Scheduled Task", "Persistence"),
    "T1543.003": ("Windows Service", "Persistence"),
    "T1547.001": ("Registry Run Keys", "Persistence"),
    "T1136.001": ("Create Local Account", "Persistence"),
    "T1098": ("Account Manipulation", "Persistence"),
    "T1068": ("Exploitation for Privilege Escalation", "Privilege Escalation"),
    "T1078.003": ("Local Accounts", "Privilege Escalation"),
    "T1070.001": ("Clear Windows Event Logs", "Defense Evasion"),
    "T1562.001": ("Disable or Modify Tools", "Defense Evasion"),
    "T1027": ("Obfuscated Files or Information", "Defense Evasion"),
    "T1003.001": ("LSASS Memory", "Credential Access"),
    "T1003.002": ("Security Account Manager", "Credential Access"),
    "T1552.001": ("Credentials In Files", "Credential Access"),
    "T1110": ("Brute Force", "Credential Access"),
    "T1110.003": ("Password Spraying", "Credential Access"),
    "T1621": ("MFA Request Generation", "Credential Access"),
    "T1558.003": ("Kerberoasting", "Credential Access"),
    "T1046": ("Network Service Discovery", "Discovery"),
    "T1087": ("Account Discovery", "Discovery"),
    "T1135": ("Network Share Discovery", "Discovery"),
    "T1018": ("Remote System Discovery", "Discovery"),
    "T1021.001": ("Remote Desktop Protocol", "Lateral Movement"),
    "T1021.002": ("SMB/Windows Admin Shares", "Lateral Movement"),
    "T1550.002": ("Pass the Hash", "Lateral Movement"),
    "T1570": ("Lateral Tool Transfer", "Lateral Movement"),
    "T1005": ("Data from Local System", "Collection"),
    "T1039": ("Data from Network Shared Drive", "Collection"),
    "T1213": ("Data from Information Repositories", "Collection"),
    "T1560.001": ("Archive via Utility", "Collection"),
    "T1071.001": ("Web Protocols", "Command and Control"),
    "T1071.004": ("DNS", "Command and Control"),
    "T1105": ("Ingress Tool Transfer", "Command and Control"),
    "T1572": ("Protocol Tunneling", "Command and Control"),
    "T1041": ("Exfiltration Over C2 Channel", "Exfiltration"),
    "T1048": ("Exfiltration Over Alternative Protocol", "Exfiltration"),
    "T1048.003": ("Exfil. Over Unencrypted Non-C2 Protocol", "Exfiltration"),
    "T1567.002": ("Exfiltration to Cloud Storage", "Exfiltration"),
    "T1486": ("Data Encrypted for Impact", "Impact"),
    "T1490": ("Inhibit System Recovery", "Impact"),
    "T1489": ("Service Stop", "Impact"),
}


def tactica(tecnica: str) -> str | None:
    if tecnica in TECNICAS:
        return TECNICAS[tecnica][1]
    padre = tecnica.split(".")[0]
    return TECNICAS[padre][1] if padre in TECNICAS else None


def nombre(tecnica: str) -> str:
    if tecnica in TECNICAS:
        return TECNICAS[tecnica][0]
    padre = tecnica.split(".")[0]
    return TECNICAS[padre][0] if padre in TECNICAS else tecnica
