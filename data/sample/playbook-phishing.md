# Playbook: phishing email reported by a user

## Detection
A user reports a suspicious email through the "Report phishing" button, or the mail gateway flags a message.
MITRE ATT&CK mapping: T1566.001 (Spearphishing Attachment) and T1566.002 (Spearphishing Link).

## Triage
1. Collect the original email as an .eml file with full headers.
2. Check the sender domain, SPF, DKIM and DMARC results in the headers. A DMARC "fail" is a strong signal.
3. Extract URLs and attachments. Analyse URLs with urlscan.io and attachment hashes (SHA-256) with VirusTotal. Never open attachments on a workstation.
4. Search the mail logs to find every recipient of the same campaign (same sender, subject or URL).

## Severity
- LOW: no click, no attachment opened.
- MEDIUM: link clicked but no credentials entered.
- HIGH: credentials entered or attachment executed. Treat as an account or host compromise.

## Containment
- Purge the email from all mailboxes and block the sender domain and URLs on the gateway and proxy.
- If credentials were entered: reset the password, revoke active sessions and tokens, and check MFA registrations for unknown devices.
- If an attachment was executed: isolate the host with the EDR and start the malware playbook.

## Closing
Thank the reporting user, add the IOCs to the threat intelligence platform and send an awareness reminder if the campaign was large.
