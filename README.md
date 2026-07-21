# ⚔️ The Witcher III — Data Compendium

> An advanced interactive analytics dashboard built with **Streamlit** for exploring the world of The Witcher 3: Wild Hunt — characters, monsters, weapons, and armors.

[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.59-red?logo=streamlit)](https://streamlit.io)
[![Plotly](https://img.shields.io/badge/Plotly-6.9-purple?logo=plotly)](https://plotly.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow)](LICENSE)

---

## 🧭 Overview

The Witcher III Data Compendium is a full-stack data analytics application with **6 interactive pages**, dynamic filters, radar charts, 3D scatter plots, network graphs, a smart budget optimizer, and a monster hunt planner — all themed in the dark aesthetic of The Witcher universe.

| Category | Count |
|---|---|
| 👤 Characters | 50 |
| 🐉 Monsters | 72 |
| ⚔️ Weapons | 70 |
| 🛡️ Armors | 103 |
| 🖼️ Images | 295 |

---

## 🗺️ Pages & Features

### 🏠 Overview
- Live metrics for all 4 categories
- Monster class donut chart + threat score histogram
- Average weapon damage & armor protection bar charts
- Full-dataset interactive **Sunburst chart** (drill down by category → subtype)
- Top 10 most dangerous monsters gallery
- Featured characters gallery

### 👤 Characters
- **Demographics tab** — Gender pie, Race bar, Profession treemap, Nationality bar, Race×Gender heatmap, Abilities frequency
- **Network Graph** — Spring-layout graph connecting characters by shared nationality (node size = connections)
- **Gallery** — Paginated image grid with sort controls
- **Profile viewer** — Full character card with image, bio, stats, and abilities
- **Table + Biography keyword search** — Search across all character descriptions

### 🐉 Monsters
- **Analysis tab** — Class donut, difficulty strip plot, hunting grounds frequency, violin plot
- **Vulnerability Matrix** — Class × Weakness heatmap, most effective tools bar chart, weaknesses vs difficulty scatter with OLS trendline
- **Hunt Planner** — Select any monster → image, threat gauge, stat bars, combat checklist, bestiary entry, same-class gallery
- **Gallery & Table** with filters (class, vulnerability, difficulty range)

### ⚔️ Weapons
- **Stats tab** — Type pie, category bar, damage violin, price×damage scatter with OLS trendline, ranking tables (highest damage / best value / best dmg-per-weight)
- **3D Scatter + Parallel Coordinates** — Explore Damage × Price × Weight in 3D; brush and reorder axes in parallel coords
- **Radar Comparator** — Pick any two weapons, see overlaid radar chart + side-by-side stat table with winner column

### 🛡️ Armors
- **Stats tab** — Slot pie, category bar, protection violin, price×protection scatter, ranking tables
- **3D Scatter + Parallel Coordinates**
- **Loadout Builder** — Choose 4 armor slots + 3 weapons; live totals for Protection, Damage, Weight, Cost; Witcher set bonus detection (Wolven/Griffin/Ursine/Feline) with progress bars; loadout radar chart

### 🔮 Smart Toolkit
- **💰 Budget Optimizer** — Set an oren budget → greedy algorithm finds the best affordable steel sword, silver sword, and armor pieces; shows items with images
- **🗺️ Location Hunter** — Select a region → see every monster found there + recommended preparation checklist + gallery
- **🌍 Cross-Universe Analysis** — Characters vs Monsters per region, monster class breakdown by world region, Character Nationality × Profession heatmap
- **📊 Advanced Stats** — Correlation matrices, scatter matrix, descriptive statistics for all numeric columns

---

## 🚀 Quick Start (Local)

### Prerequisites
- Python 3.10+
- Git

### Installation

```bash
# 1. Clone the repo
git clone https://github.com/hakkache/witcher3-compendium.git
cd witcher3-compendium

# 2. Create and activate virtual environment
python -m venv venv

# Windows
venv\Scripts\activate

# macOS / Linux
source venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run the app
streamlit run app.py
```

Open **http://localhost:8501** in your browser.

---

## ☁️ Live Demo

Deployed on **Streamlit Community Cloud** (free):

👉 **[Launch App]([https://hakkache-witcher3-compendium.streamlit.app](https://witcher3-compendium-zg6i3tppskqdzus7tbfmn4.streamlit.app/]))** *(link active after deployment)*

---

## 🛠️ Tech Stack

| Library | Purpose |
|---|---|
| [Streamlit](https://streamlit.io) | Web app framework |
| [Pandas](https://pandas.pydata.org) | Data manipulation |
| [NumPy](https://numpy.org) | Numerical computing |
| [Plotly](https://plotly.com/python) | Interactive charts (bar, scatter, 3D, radar, sunburst…) |
| [NetworkX](https://networkx.org) | Character relationship graph |
| [Pillow](https://python-pillow.org) | Image loading |
| [Statsmodels](https://www.statsmodels.org) | OLS trendlines in scatter plots |

---

## 📁 Project Structure

```
witcher3-compendium/
├── app.py                 # Main Streamlit application
├── build_dataset.py       # Standalone dataset builder (no API needed)
├── fetch_witcher_data.py  # API-based data fetcher (optional)
├── requirements.txt       # Python dependencies
├── characters.csv         # 50 characters with metadata
├── monsters.csv           # 72 monsters with vulnerability data
├── weapons.csv            # 70 weapons with stats
├── armors.csv             # 103 armor pieces with stats
└── images/
    ├── characters/        # 50 character portraits
    ├── monsters/          # 72 monster images
    ├── weapons/           # 70 weapon images
    └── armors/            # 103 armor images
```

---

## 📊 Data Source

Data and images sourced from the [WitcherAPI](https://github.com/diwashrestha/WitcherAPI) project by [@diwashrestha](https://github.com/diwashrestha).  
Game content © CD Projekt Red. This project is for educational / portfolio purposes only.

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.
