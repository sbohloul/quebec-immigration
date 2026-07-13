# Quebec PSTQ Draw Results Dashboard

Automated, always-updated dashboard for Quebec's **Programme de sélection des travailleurs qualifiés** (PSTQ) / Skilled Worker Selection Program draw results.

- 📊 **Automated Daily Updates** — GitHub Actions runs the scraper every day at midnight UTC
- 🌍 **Always Accessible** — Static HTML hosted on GitHub Pages (no server needed)
- 📈 **Rich Charts** — Interactive score trends and occupation tracking
- 🎯 **Watchlist** — Track specific occupations (Carpenters, Daycare Workers, etc.)

## Setup (One-Time)

### 1. Create a GitHub Repository

```bash
# Initialize git (if not already done)
git init
git add .
git commit -m "Initial commit: PSTQ dashboard with daily automation"

# Create a new repository on GitHub at https://github.com/new
# Then add the remote (replace YOUR_USERNAME and YOUR_REPO):
git remote add origin https://github.com/YOUR_USERNAME/YOUR_REPO.git
git branch -M main
git push -u origin main
```

### 2. Enable GitHub Pages

1. Go to your repository on GitHub
2. Click **Settings** → **Pages** (on the left sidebar)
3. Under "Build and deployment":
   - **Source**: Select "Deploy from a branch"
   - **Branch**: Select `main`
   - **Folder**: Select `/ (root)`
4. Click **Save**

Your dashboard will be live at: `https://YOUR_USERNAME.github.io/YOUR_REPO/`

### 3. Verify the Workflow

1. Go to **Actions** tab on GitHub
2. Click **Daily PSTQ Draw Update** on the left
3. Click **Run workflow** → **Run workflow** (to test manually)
4. Monitor the run — it should complete in ~30 seconds

The workflow will:
- ✅ Scrape the latest PSTQ draw data from quebec.ca
- ✅ Update the local SQLite database (`draws.db`)
- ✅ Generate a new `index.html` dashboard
- ✅ Automatically commit and push changes (if any)

## Local Development

### Run the Streamlit Dashboard Locally

```bash
# Install dependencies
pip install -r requirements.txt

# Run the Streamlit app
streamlit run app.py
```

Opens at `http://localhost:8501`

### Generate HTML Manually

```bash
python generate_html.py
```

Creates/updates `index.html` in the root directory.

## How It Works

```
┌─────────────────────────────────────────┐
│   GitHub Actions (Daily, 00:00 UTC)     │
├─────────────────────────────────────────┤
│  1. Scraper fetches from quebec.ca      │
│  2. Database (draws.db) is updated      │
│  3. HTML dashboard is generated         │
│  4. Changes auto-committed & pushed     │
└──────────────┬──────────────────────────┘
               │
               ↓
      ┌────────────────────┐
      │  GitHub Pages      │
      │  Serves index.html │
      │  (publicly online) │
      └────────────────────┘
```

## File Structure

```
.
├── app.py                    # Streamlit dashboard (local use)
├── scraper.py               # Fetches PSTQ draw data
├── db.py                    # SQLite database operations
├── generate_html.py         # Generates static HTML
├── draws.db                 # SQLite database (auto-updated)
├── index.html               # Generated dashboard (served by GitHub Pages)
├── requirements.txt         # Python dependencies
├── README.md                # This file
└── .github/workflows/
    └── daily-update.yml     # GitHub Actions workflow
```

## Customization

### Change Update Schedule

Edit `.github/workflows/daily-update.yml`:

```yaml
on:
  schedule:
    # Change the cron time (format: minute hour day month day-of-week)
    - cron: '0 12 * * *'  # Run daily at noon UTC instead
```

[Cron syntax guide](https://crontab.guru/)

### Add/Remove Tracked Occupations

Edit the `WATCHLIST` in both `app.py` and `generate_html.py`:

```python
WATCHLIST = {
    "Your Occupation": {
        "nocs": ["12345"],  # NOC code
        "description": "Your description",
    },
    # ... more entries
}
```

### Adjust Scraper Behavior

- **Years to track**: Edit `YEARS` in `app.py` and `generate_html.py`
- **Scraper parsing**: Modify `scraper.py` if Quebec's website structure changes

## Troubleshooting

### Dashboard not updating?

1. **Check workflow runs**: Go to **Actions** tab → check for failures
2. **Check scraper output**: The workflow log shows if scraping succeeded
3. **Manual test**: Run `python scraper.py` locally to verify parsing

### GitHub Pages not showing?

1. Verify **Settings** → **Pages** is set to "Deploy from a branch" (root folder)
2. Wait 1-2 minutes after the first push
3. Clear your browser cache

### Scraper fails (page structure changed)?

The Quebec website structure may have changed. Edit `scraper.py` to update the parsing logic, then:

```bash
git add scraper.py
git commit -m "fix: update scraper for new page structure"
git push
```

## Contributing

Feel free to extend this project:

- Add more occupation tracking
- Improve chart visualizations
- Add historical trend analysis
- Create alerts for score changes

## License

This project is provided as-is. Data sourced from [quebec.ca](https://www.quebec.ca).
