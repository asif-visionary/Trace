# Third-Party Notices and Attributions

Trace incorporates or interfaces with the following open-source packages and libraries. Each component remains subject to its respective license terms.

## WhatsApp Chat Exporter
- Package: `whatsapp-chat-exporter` (version 0.13.1)
- Repository: https://github.com/KnugiHK/WhatsApp-Chat-Exporter
- PyPI: https://pypi.org/project/whatsapp-chat-exporter/
- License: MIT License
- Usage in Trace: Isolated subprocess CLI adapter (`wtsexporter`) in `backend/app/services/parsers/whatsapp_parser.py` for offline parsing of authorized exported WhatsApp chats and databases. Original source code is not vendored into Trace.

### MIT License Text (WhatsApp Chat Exporter)
Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Other Core Open-Source Libraries
- FastAPI / Starlette / Pydantic (MIT)
- SQLAlchemy / Alembic (MIT), psycopg (LGPL-3.0-or-later)
- Pandas (BSD-3-Clause), NetworkX (BSD-3-Clause)
- ReportLab (BSD), pypdf (BSD-3-Clause), python-docx (MIT), openpyxl (MIT), Pillow (HPND), Scapy (GPL-2.0-only)
- React, TypeScript, Tailwind CSS, @xyflow/react, Recharts, Lucide React, date-fns (MIT / Apache-2.0)
