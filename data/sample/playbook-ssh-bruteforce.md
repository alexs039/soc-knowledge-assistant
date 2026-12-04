# Playbook: SSH brute-force attack

## Detection
An SSH brute-force attack is suspected when a single source IP produces more than 20 failed SSH logins in 5 minutes.
Typical signals: Wazuh rule 5712 ("sshd: brute force trying to get access to the system"), Snort SID 2001219, or many "Failed password" lines in /var/log/auth.log.
MITRE ATT&CK mapping: T1110.001 (Brute Force: Password Guessing).

## Triage
1. Identify the source IP, the targeted accounts and the time window.
2. Check the IP reputation on AbuseIPDB. A confidence score above 75 is considered malicious.
3. Check if any login from this IP succeeded ("Accepted password" or "Accepted publickey"). A success after many failures must be escalated as a possible compromise (severity HIGH).

## Containment
- Block the IP on the firewall: `sudo ufw deny from <IP>` or add it to the fail2ban jail.
- If a login succeeded: lock the account (`sudo passwd -l <user>`), kill its sessions (`sudo pkill -KILL -u <user>`) and isolate the host.

## Hardening
- Disable password authentication (`PasswordAuthentication no` in /etc/ssh/sshd_config) and use SSH keys.
- Disable root login (`PermitRootLogin no`).
- Enable fail2ban with `maxretry = 5` and `bantime = 1h`.

## Closing
Document the IOC (IP, accounts, timestamps) in the ticket and report the IP to AbuseIPDB.
