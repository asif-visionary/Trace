# WhatsApp Chat Exporter Integration

Trace integrates the upstream MIT-licensed package `whatsapp-chat-exporter==0.13.1` (`wtsexporter`) through an isolated subprocess adapter at `backend/app/services/parsers/whatsapp_parser.py`.

## Design & Isolation Rules
- **No Vendoring**: Installed directly from PyPI as `whatsapp-chat-exporter==0.13.1`; MIT attribution appears in `THIRD_PARTY_NOTICES.md`.
- **Safe Subprocess Invocation**: Invoked exclusively with explicit argument arrays (`shell=False`), `stdin=subprocess.DEVNULL`, `timeout=45s`, inside an isolated temporary folder (`backend/storage/temp/wts_{case_id}_{uuid}`) that is deleted unconditionally in a `finally` block.
- **No Secret Persistence**: Optional decryption keys for authorized `.crypt12`, `.crypt14`, or `.crypt15` Android backups are passed transiently in memory only during ingestion, never written to PostgreSQL tables (`evidence_files`, `audit_events`), never written to disk logs, and cleared from React state immediately after submission.

## Supported Workflows
1. **Exported Chats (`.txt`)**: Validates with `wtsexporter -e ... -o ... --no-html --no-banner --assume-first-as-me` and parses Android/iOS date variants (`DD/MM/YYYY, HH:MM`, `[DD/MM/YY, HH:MM:SS AM/PM]`) with exact 1-based physical line ranges and attachment references (`(file attached)`, `<Media omitted>`).
2. **Unencrypted Android / iOS Databases (`.db`, `.sqlite`)**: Invokes `wtsexporter -a / -i -d ... -j wts_export.json --no-html --no-banner` cleanly and translates `chat.to_json()` message collections into canonical `ParsedRecord` objects (`location_type="message_sequence"`, `location_label="chat:<name> seq#<id>"`).
3. **Encrypted Android Backups (`.crypt12`, `.crypt14`, `.crypt15`)**: Marked `PARTIALLY SUPPORTED`. Executes only when the investigator explicitly provides an authorized key at upload time **and** optional `pycryptodome` + `javaobj-py3` (`android_backup` extras) are installed; otherwise preserves the original file read-only with a clear warning.
4. **Encrypted iOS Backups**: Out of scope without prior authorized decryption.

## Unified Investigation Pipeline Flow
Normalized WhatsApp records enter the exact same Trace engine as logs, emails, financial CSVs, and PCAPs:
`whatsapp_parser.py` -> `extraction.py` (phones, URLs, accounts, UPI/txn IDs) -> `normalisation.py` -> `correlation.py` -> `timeline.py` -> `detection.py` -> `pipeline.get_case_communications()` -> `reporting.py`.
