# Destination Art Poster Generator

A local **Streamlit** web application for batch-generating minimalist, geometric travel art posters for multiple cities at once. Each poster follows a structured **70% recognizable landmark + 30% geometric abstraction** editorial illustration prompt.

## Features

- **Zero-Token City Validation:** Uses the free [Open-Meteo Geocoding API](https://open-meteo.com/en/docs/geocoding-api) (GeoNames data) to verify that each input is a real city or town, normalize spelling, and reject countries or invalid names before spending any image-generation quota.
- **Interactive Batch Queue:** Add cities one by one, view the live total count, remove individual entries, or clear the queue before running.
- **Configurable Output:** Choose between multiple image models, aspect ratios (`2:3`, `3:4`, `9:16`, `4:5`, `1:1`), and resolutions (`Standard` or `High`).
- **Resume-Safe Local Saving:** Saves each poster immediately to `./posters/<city>_poster.png` as it completes, skipping existing files on re-runs unless overwrite is enabled.
- **Gallery & Export:** Preview generated posters in a 3-column grid, open the output folder in Windows Explorer, or download the entire batch as a single `.zip` archive.

## Prerequisites

- **Python 3.10+**
- A free **Cloudflare** account (includes 10,000 free Workers AI Neurons per day with no credit card required)

## Installation

1. Clone this repository and navigate into the project directory:
   ```bat
   git clone [https://github.com/simon-ntust/city-posters.git](https://github.com/simon-ntust/city-posters.git)
   cd city-posters
   ```

2. Create and activate a virtual environment:
   ```bat
   python -m venv venv
   venv\Scripts\activate
   ```

3. Install dependencies:
   ```bat
   pip install -r requirements.txt
   ```

## Configuration

1. Log in to the [Cloudflare Dashboard](https://dash.cloudflare.com) and go to **AI → Workers AI → Use REST API**.
2. Copy your **Account ID** and generate a **Workers AI API Token**.
3. Set both credentials as environment variables in your terminal before launching the app:
   ```bat
   set CF_ACCOUNT_ID=your_cloudflare_account_id
   set CF_API_TOKEN=your_cloudflare_api_token
   ```

## Usage

1. Start the Streamlit server:
   ```bat
   python -m streamlit run app.py
   ```
2. Open `http://localhost:8501` in your browser.
3. Type a city name (e.g., `Seoul`, `Kyoto`, `Rio de Janeiro`) and press **Enter** to validate and add it to the queue.
4. Select your preferred **Model**, **Aspect Ratio**, and **Resolution**, then click **Generate Posters**.
5. Find your saved PNGs in the `posters/` folder or click **Download Batch as ZIP** in the UI.
```
