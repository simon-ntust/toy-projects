import io
import os
import time
import zipfile
from pathlib import Path
import requests
import streamlit as st
from huggingface_hub import InferenceClient

# --- Configuration ---
OUTPUT_DIR = Path(r"C:\Users\Simon\Documents\Toy Projects\city_posters\posters")

# Resolution presets mapped to exact multiples of 16 (required by FLUX models)
DIMENSIONS = {
    "Standard": {
        "2:3": (768, 1152),
        "3:4": (768, 1024),
        "9:16": (720, 1280),
        "4:5": (832, 1040),
        "1:1": (1024, 1024),
    },
    "High": {
        "2:3": (1024, 1536),
        "3:4": (1024, 1360),
        "9:16": (864, 1536),
        "4:5": (1024, 1280),
        "1:1": (1280, 1280),
    },
}

PROMPT_TEMPLATE = """DESTINATION LANDMARK-LED GEOMETRIC ART POSTER

Create a sophisticated vertical travel art poster featuring {destination}.

FORMAT
- Vertical travel art poster with generous negative space and a stable vertical composition.
- The entire image should feel like a complete, refined work of contemporary fine art.

CORE CONCEPT
The most important principle of this poster is: LANDMARK 70% + GEOMETRIC ABSTRACTION 30%.
First, clearly depict the iconic landmarks and cityscape that make {destination} instantly recognizable.
Then apply geometric simplification and contemporary color-block composition on top of that recognizable foundation.
Priority must always be: recognizable landmark first + artistic geometric simplification second.
The viewer should immediately think: “This is {destination}.”

LANDMARK PRIORITY
- Select 3–5 iconic visual elements that represent {destination}, choosing the 1–2 most recognizable landmarks as the primary visual protagonists.
- Retain enough real-world form, proportions, and distinctive architectural features so the landmarks remain clearly identifiable and visually dominant over surrounding geometric shapes.
- Simplify only unnecessary details; never break landmarks down into primitive shapes to the point where they lose their identity.

GEOMETRIC ABSTRACTION
- Use circles, semicircles, rectangles, arches, triangles, stepped blocks, simplified rooftops, and layered color fields as a supporting design language to simplify surrounding buildings, roads, rivers, hills, trees, background skylines, and negative spaces.
- Keep landmarks at ~70% recognizable real-world form and ~30% geometric simplification.

COMPOSITION
- Keep approximately the upper 40–50% of the poster as spacious, quiet sky or open negative space.
- At the upper center, place ONLY the destination name: "{destination_upper}"
- Typography: small, refined uppercase English thin sans-serif with wide letter spacing in a clean solid color.
- No additional text, no slogan, no subtitle, no descriptive copy.
- Build the cityscape in the lower half with the primary landmark as the main focal point, framed by secondary local architecture, rooftops, bridges, trees, rivers, or hills.

RECOGNIZABILITY & VISUAL HIERARCHY
1. Primary landmark
2. Overall city silhouette
3. Regional architectural characteristics
4. Natural environment
5. Decorative geometric forms
Even at small thumbnail size, {destination} must remain unmistakably recognizable.

COLOR PALETTE & TEXTURE
- Use a limited, sophisticated palette of 6–10 muted colors suited to {destination} (such as soft sky blue, mineral blue, deep ultramarine, muted coral, dusty salmon, faded terracotta, pale mint, muted teal, soft cream, warm off-white). Avoid neon or overly saturated primary colors.
- Ensure clear color contrast between the main landmarks and the background.
- Introduce subtle handmade print textures (paper fibers, dry brush, gouache, colored pencil, silkscreen) with slight tonal variation—never flat digital vector art, and never aged paper, sepia, or yellowed vintage filters.

VISUAL STYLE & AVOID
- Scandinavian editorial illustration, mid-century geometric art, contemporary museum-shop architectural print, quiet cosmopolitan mood.
- Avoid: extreme abstraction, giant dominant circles/semicircles, photorealism, 3D rendering, cute characters, cartoon styles, travel sticker aesthetics, gold decorative elements, or extra text.

FINAL VISUAL TEST
Within the first second, the viewer immediately senses this is {destination}, while on closer inspection it feels like a refined contemporary fine-art print.
"""


def get_hf_client() -> InferenceClient:
    token = os.environ.get("HF_TOKEN")
    if not token:
        st.error("HF_TOKEN is missing. Set it in Command Prompt (`set HF_TOKEN=hf_...`) before launching.")
        st.stop()
    return InferenceClient(api_key=token)


def validate_city(query: str) -> dict:
    """Validate a city name via Open-Meteo's free Geocoding API (zero tokens)."""
    try:
        resp = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": query, "count": 5, "language": "en", "format": "json"},
            timeout=5,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
    except requests.RequestException as e:
        return {"is_valid_city": False, "reason": f"Geocoding lookup failed: {e}"}

    if not results:
        return {
            "is_valid_city": False,
            "reason": "City not found. Check the spelling and try again.",
        }

    # Reject if the top match is a country (feature_code starts with PCL)
    if results[0].get("feature_code", "").startswith("PCL"):
        return {
            "is_valid_city": False,
            "reason": f"'{results[0]['name']}' is a country. Please enter a specific city.",
        }

    # Keep only populated places (cities, towns, capitals: feature_code starts with PPL)
    cities = [r for r in results if r.get("feature_code", "").startswith("PPL")]
    if not cities:
        return {
            "is_valid_city": False,
            "reason": "Not recognized as a valid city or town.",
        }

    top = cities[0]
    return {
        "is_valid_city": True,
        "canonical_name": top["name"],
        "country": top.get("country", ""),
    }


def generate_with_retry(client: InferenceClient, prompt: str, model: str, width: int, height: int):
    """Call Hugging Face Inference API with automatic retry if a model is cold-starting."""
    for attempt in range(3):
        try:
            return client.text_to_image(
                prompt=prompt,
                model=model,
                width=width,
                height=height,
            )
        except Exception as e:
            err_msg = str(e).lower()
            if ("503" in err_msg or "loading" in err_msg) and attempt < 2:
                time.sleep(10)
                continue
            raise


def build_zip_bytes(items: list[dict]) -> bytes:
    """Bundle generated poster PNGs into an in-memory ZIP archive."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for item in items:
            path = Path(item["path"])
            if path.exists():
                zf.write(path, arcname=path.name)
    buffer.seek(0)
    return buffer.getvalue()


# --- Page Setup & Session State ---
st.set_page_config(page_title="City Poster Generator", layout="centered")
st.title("Destination Art Poster Generator")

if "cities" not in st.session_state:
    st.session_state.cities = []

if "generated_posters" not in st.session_state:
    st.session_state.generated_posters = []

client = get_hf_client()

# --- Step 1: Add & Validate Cities ---
with st.form("add_city_form", clear_on_submit=True):
    col_input, col_btn = st.columns([4, 1])
    city_input = col_input.text_input(
        "Enter a city name",
        placeholder="Type a city (e.g., Seoul, Rio de Janeiro, Kyoto) and press Enter...",
        label_visibility="collapsed",
    )
    submitted = col_btn.form_submit_button("Add City", use_container_width=True)

if submitted:
    cleaned = city_input.strip()
    if not cleaned:
        st.warning("Please type a city name first.")
    elif any(c["name"].lower() == cleaned.lower() for c in st.session_state.cities):
        st.info(f"**{cleaned}** is already in your list.")
    else:
        with st.spinner(f"Verifying '{cleaned}'..."):
            check = validate_city(cleaned)

        if check["is_valid_city"]:
            if any(
                c["name"].lower() == check["canonical_name"].lower()
                for c in st.session_state.cities
            ):
                st.info(f"**{check['canonical_name']}** is already in your list.")
            else:
                st.session_state.cities.append(
                    {"name": check["canonical_name"], "country": check["country"]}
                )
                st.success(f"Added **{check['canonical_name']}**, {check['country']}")
        else:
            st.error(f"Could not add '{cleaned}': {check['reason']}")

st.divider()

# --- Step 2: Confirm Count & Manage Queue ---
total_count = len(st.session_state.cities)
header_col, clear_col = st.columns([4, 1])
header_col.subheader(f"Queued Cities: {total_count}")

if total_count > 0:
    if clear_col.button("Clear All", use_container_width=True):
        st.session_state.cities = []
        st.rerun()

    for idx, city in enumerate(st.session_state.cities):
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"**{idx + 1}. {city['name']}** — *{city['country']}*")
        if c2.button("Remove", key=f"del_{idx}", use_container_width=True):
            st.session_state.cities.pop(idx)
            st.rerun()
else:
    st.caption("No cities added yet. Type a city above and press Enter to build your batch.")

st.divider()

# --- Step 3: Batch Settings & Generation ---
col_m, col_a, col_r = st.columns(3)
image_model = col_m.selectbox(
    "Hugging Face Model",
    [
        "black-forest-labs/FLUX.1-dev",
        "black-forest-labs/FLUX.1-schnell",
        "stabilityai/stable-diffusion-3.5-large",
    ],
    index=0,
)
aspect_ratio = col_a.selectbox(
    "Aspect Ratio",
    ["2:3", "3:4", "9:16", "4:5", "1:1"],
    index=0,
)
quality = col_r.selectbox("Resolution", ["Standard", "High"], index=0)

width, height = DIMENSIONS[quality][aspect_ratio]
st.caption(f"Output dimensions: **{width} × {height} px** (`$0.00` via Hugging Face free tier)")

overwrite = st.checkbox("Regenerate if poster file already exists", value=False)

if st.button(
    f"Generate {total_count} Poster{'s' if total_count != 1 else ''}",
    type="primary",
    disabled=(total_count == 0),
    use_container_width=True,
):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    st.session_state.generated_posters = []
    progress = st.progress(0)
    status_box = st.empty()
    live_cols = st.columns(3)

    for idx, city_obj in enumerate(st.session_state.cities):
        city_name = city_obj["name"]
        safe_name = city_name.lower().replace(" ", "_")
        output_path = OUTPUT_DIR / f"{safe_name}_poster.png"

        status_box.info(f"[{idx + 1}/{total_count}] Generating **{city_name}**...")

        if output_path.exists() and not overwrite:
            status_box.write(f"[{idx + 1}/{total_count}] Loaded existing **{city_name}** poster.")
            st.session_state.generated_posters.append(
                {"name": city_name, "path": str(output_path)}
            )
            with live_cols[idx % 3]:
                st.image(str(output_path), caption=city_name, use_container_width=True)
            progress.progress((idx + 1) / total_count)
            continue

        prompt = PROMPT_TEMPLATE.format(
            destination=city_name,
            destination_upper=city_name.upper(),
        )

        try:
            image = generate_with_retry(client, prompt, image_model, width, height)
            image.save(output_path)
            st.session_state.generated_posters.append(
                {"name": city_name, "path": str(output_path)}
            )
            with live_cols[idx % 3]:
                st.image(str(output_path), caption=city_name, use_container_width=True)

        except Exception as e:
            st.error(f"Error generating {city_name}: {e}")

        progress.progress((idx + 1) / total_count)
        if idx + 1 < total_count:
            time.sleep(2)

    status_box.success(f"Finished! All posters saved to `{OUTPUT_DIR}`")
    st.rerun()

# --- Step 4: Persistent Gallery & Folder / ZIP Actions ---
if st.session_state.generated_posters:
    st.divider()
    st.subheader(f"Generated Gallery ({len(st.session_state.generated_posters)})")

    action_col1, action_col2 = st.columns(2)
    if action_col1.button("Open Output Folder", use_container_width=True):
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        os.startfile(OUTPUT_DIR)

    zip_data = build_zip_bytes(st.session_state.generated_posters)
    action_col2.download_button(
        label="Download Batch as ZIP",
        data=zip_data,
        file_name="city_posters.zip",
        mime="application/zip",
        use_container_width=True,
    )

    gallery_cols = st.columns(3)
    for idx, item in enumerate(st.session_state.generated_posters):
        if Path(item["path"]).exists():
            with gallery_cols[idx % 3]:
                st.image(item["path"], caption=item["name"], use_container_width=True)