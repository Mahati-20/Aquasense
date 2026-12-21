# AquaSense operations guide

## Launch and smoke test

Use Python 3.12. The Windows launcher is run.bat at the repository root. It delegates to the nested launcher. To run from a shell, enter AquaSense and install in a fresh virtual environment using the commands in [README](AquaSense/README.md). For a POSIX shell run the following from the repository root.

```sh
cd AquaSense
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
python -m streamlit run streamlit_app.py --server.address 127.0.0.1 --server.port 8501
```

Use /_stcore/health for process health. Then open two private browser contexts, enter a manual station in one and verify it is absent in the other. Upload the included sample, check the processing counts and download a report. A green health check alone does not exercise the Python script or disk.

## Render configuration for review

No deployment was performed. Use a [web service](https://render.com/docs/web-services) with root directory AquaSense, the Python runtime and a maintained 3.12 patch version via PYTHON_VERSION. Disable automatic deploys pending explicit approval. Set the health path above and allow HTTPS and WebSocket connections through the proxy.

* Build with `python -m pip install --upgrade pip && python -m pip install -r requirements.txt && python -m pip check`.
* Start with `python -m streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port $PORT`. PORT is supplied by Render. AQUASENSE_PORT is for the local Windows launcher.
* Attach a paid [persistent disk](https://render.com/docs/disks) at /var/data and set AQUASENSE_DATA_DIR=/var/data/visitors. Use one instance and one writer process. The mount is available at runtime only. Do not count on free persistent storage. Keep storage outside static assets and Git.
* Enable access limits and resource monitoring before public traffic. Measure simultaneous workbooks, session memory, disk space and report latency under the actual plan. Neither a disk nor a database file restores browser identity. Third-party map tile requests can reveal an approximate viewed area to the tile provider.
* Do not expose the Solara launcher, test files or a directory listing. Retain Streamlit CORS and XSRF protections. Check proxy origin, hostname, WebSocket support and upload limits if connections or uploads fail. For a blank app check the working directory, Python version and server logs privately. Do not paste observations or secrets into a support ticket.

## Data life cycle and recovery

There is no account or recovery token. A 256-bit random server-generated filename identifies each anonymous store. No URL or input selects it. A new browser session creates an empty database. Download results before refresh, closing the tab or service restart. Raw uploads are processed in memory. Processed observations, actions, workflow flags and run summaries go into the private store. SQLite schema creation is idempotent. A lookup index is additive.

A session checks expiry on first use and then at most hourly on reruns. Only generated visitor database names with a modification time older than 24 hours are eligible. Cleanup is traffic driven. Idle deployments can retain files longer. For an operator sweep run the following under the same service account and directory settings during maintenance.

```sh
python -c "import time; from aquasense.privacy import directory, expire; expire(directory(), time.time())"
```

The safe cutover is side by side. No legacy row has verified ownership. Do not copy shared aquasense.sqlite3 into visitor stores. Stop the old local service, restrict the directory to the operator, and archive the legacy database before switching versions. From AquaSense, run the following with a new destination on protected storage.

```sh
python -c "from aquasense.privacy import backup; backup('aquasense.sqlite3','/secure/archive/aquasense-before.sqlite3')"
```

The helper uses SQLite online backup, refuses an existing target and runs integrity_check. Confirm table counts against the original. Keep encrypted operator archives separate. Do not archive temporary visitor data by default. Align any provider snapshots with the retention notice and verify deletion procedures before public use. To recover the legacy application offline, stop writes, preserve the damaged file, use backup on the archive to create a new file, verify counts and integrity and restore only to a restricted legacy installation. To roll back Streamlit, stop service, restore a reviewed isolated version and rerun the smoke test. Never expose the pre-isolation application publicly. If storage is unavailable or full, take the service offline until permissions and capacity are restored.

## Scientific scope

The [CPCB criteria, table 2.1](https://cpcb.nic.in/openpdffile.php?id=UmVwb3J0RmlsZXMvTmV3SXRlbV8xMDNfc3RhdHVzb2Z3YXRlcnF1YWxpdHlwYWNrYWdlLnBkZg%3D%3D#page=9) support pH 6.5–8.5 and dissolved oxygen at least 5 mg/L for Class B. Total coliform and BOD are absent. [BIS IS 10500:2012 table 1](https://nmc.gov.in/assets/admin/upload/download/Ann__10b_Env_Std_BIS10500-2012_Drinking_Water__April_23.pdf#page=3) lists pH 6.5–8.5 and turbidity 1 NTU acceptable, with 5 NTU permissible only in the absence of another source. Moderate is an application warning. Neither profile establishes safety or full compliance. Unrated measurements remain available for context. Check applicable amendments before formal use. No automatic CPCB feed or physical sensors are connected.
