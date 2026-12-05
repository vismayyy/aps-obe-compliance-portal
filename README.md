# APS College of Engineering — OBE & Academic Compliance Portal

Full-stack web application built for **Department of Information Science & Engineering, APS College of Engineering (VTU — BCS302: Digital Design & Computer Organization)**.

## Features
1. **OBE & CO1–CO5 Attainment Tracker:** Tracks student USNs across CO1–CO5 and automatically displays a `Yes ✓` completion badge when all 5 Course Outcomes meet the target threshold, plus NBA/NAAC CSV export.
2. **Bloom's Taxonomy Question Paper Generator:** Generates randomized DDCO question papers tagged by Course Outcome (`CO1`–`CO5`) and Bloom's level (`L2`–`L6`) with a toggleable Answer Key.
3. **Lab Assignment Plagiarism & AI-Writing Checker:** Cross-checks lab reports against stored classmate submissions using 3-gram Jaccard similarity and AI-writing heuristics.

## Tech Stack
- **Backend:** Python, FastAPI, Uvicorn, SQLite
- **Frontend:** HTML5, CSS3, Vanilla JavaScript (REST API integration)
