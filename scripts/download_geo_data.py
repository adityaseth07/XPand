"""
X-Pand Data Downloader
Downloads SRTM elevation tiles and VIIRS nighttime lights for target cities.
No API keys required — uses public AWS S3 bucket for SRTM.

Usage: python scripts/download_geo_data.py
"""

import os
import sys
import gzip
import shutil
import urllib.request
import ssl
import time

# ============================================================
# Configuration — Target cities and their bounding boxes
# ============================================================
CITIES = {
    "delhi": {
        "name": "Delhi NCR",
        "lat_range": (28, 29),   # SRTM tiles cover 1°x1° cells
        "lon_range": (76, 78),
        "bbox": (28.40, 76.80, 28.90, 77.40),  # south, west, north, east
    },
    "mumbai": {
        "name": "Mumbai",
        "lat_range": (18, 20),
        "lon_range": (72, 73),
        "bbox": (18.85, 72.75, 19.30, 73.05),
    },
    "bangalore": {
        "name": "Bangalore",
        "lat_range": (12, 14),
        "lon_range": (77, 78),
        "bbox": (12.85, 77.45, 13.10, 77.75),
    },
}

# Base directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRTM_DIR = os.path.join(BASE_DIR, "data", "raw", "srtm")
VIIRS_DIR = os.path.join(BASE_DIR, "data", "raw", "viirs")

# AWS public S3 bucket for SRTM (no credentials needed)
SRTM_BASE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/skadi"


def create_dirs():
    """Create output directories if they don't exist."""
    os.makedirs(SRTM_DIR, exist_ok=True)
    os.makedirs(VIIRS_DIR, exist_ok=True)
    print(f"[OK] Output dirs ready:")
    print(f"     SRTM  -> {SRTM_DIR}")
    print(f"     VIIRS -> {VIIRS_DIR}")
    print()


def download_file(url, dest_path, description=""):
    """Download a file with progress indication."""
    if os.path.exists(dest_path):
        size_mb = os.path.getsize(dest_path) / (1024 * 1024)
        print(f"  [SKIP] Already exists: {os.path.basename(dest_path)} ({size_mb:.1f} MB)")
        return True

    print(f"  [DOWNLOADING] {description or url}")
    print(f"    -> {dest_path}")

    # Create SSL context that doesn't verify (some corporate networks block certs)
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    try:
        req = urllib.request.Request(url, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) XPand-DataFetcher/1.0"
        })
        
        with urllib.request.urlopen(req, context=ctx, timeout=120) as response:
            total_size = response.headers.get("Content-Length")
            total_size = int(total_size) if total_size else None

            downloaded = 0
            block_size = 65536  # 64 KB blocks
            
            with open(dest_path + ".tmp", "wb") as f:
                while True:
                    block = response.read(block_size)
                    if not block:
                        break
                    f.write(block)
                    downloaded += len(block)
                    
                    if total_size:
                        pct = (downloaded / total_size) * 100
                        mb_done = downloaded / (1024 * 1024)
                        mb_total = total_size / (1024 * 1024)
                        print(f"\r    Progress: {mb_done:.1f}/{mb_total:.1f} MB ({pct:.0f}%)", end="", flush=True)
                    else:
                        mb_done = downloaded / (1024 * 1024)
                        print(f"\r    Downloaded: {mb_done:.1f} MB", end="", flush=True)

            print()  # newline after progress
            
            # Rename tmp to final
            os.rename(dest_path + ".tmp", dest_path)
            size_mb = os.path.getsize(dest_path) / (1024 * 1024)
            print(f"  [OK] Saved: {os.path.basename(dest_path)} ({size_mb:.1f} MB)")
            return True

    except Exception as e:
        print(f"\n  [ERROR] Failed: {e}")
        # Clean up tmp file
        tmp_path = dest_path + ".tmp"
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        return False


def decompress_gzip(gz_path, out_path):
    """Decompress a .gz file."""
    if os.path.exists(out_path):
        print(f"  [SKIP] Already decompressed: {os.path.basename(out_path)}")
        return True
    
    print(f"  [DECOMPRESS] {os.path.basename(gz_path)} -> {os.path.basename(out_path)}")
    try:
        with gzip.open(gz_path, "rb") as f_in:
            with open(out_path, "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        print(f"  [OK] Decompressed: {os.path.basename(out_path)}")
        return True
    except Exception as e:
        print(f"  [ERROR] Decompress failed: {e}")
        return False


def download_srtm():
    """
    Download SRTM 30m elevation tiles from AWS public S3 bucket.
    
    Source: AWS Open Data - Terrain Tiles
    URL pattern: https://s3.amazonaws.com/elevation-tiles-prod/skadi/{N|S}{lat}/{N|S}{lat}{E|W}{lon}.hgt.gz
    
    No API key, no account, no credentials required.
    Each tile is ~25 MB compressed, ~25 MB decompressed (.hgt format).
    """
    print("=" * 60)
    print("SRTM 30m Elevation Tiles (AWS Open Data)")
    print("Source: s3://elevation-tiles-prod/skadi/")
    print("No API key required")
    print("=" * 60)
    print()

    # Compute which tiles we need
    tiles_needed = set()
    for city_key, city in CITIES.items():
        lat_min, lat_max = city["lat_range"]
        lon_min, lon_max = city["lon_range"]
        for lat in range(lat_min, lat_max + 1):
            for lon in range(lon_min, lon_max + 1):
                tiles_needed.add((lat, lon))
        print(f"  {city['name']}: lat {lat_min}-{lat_max}, lon {lon_min}-{lon_max}")
    
    print(f"\n  Total unique tiles to download: {len(tiles_needed)}")
    print()

    success_count = 0
    fail_count = 0

    for lat, lon in sorted(tiles_needed):
        # Build tile name: N28E077 format
        lat_prefix = "N" if lat >= 0 else "S"
        lon_prefix = "E" if lon >= 0 else "W"
        tile_name = f"{lat_prefix}{abs(lat):02d}{lon_prefix}{abs(lon):03d}"
        
        # URL: https://s3.amazonaws.com/elevation-tiles-prod/skadi/N28/N28E077.hgt.gz
        url = f"{SRTM_BASE_URL}/{lat_prefix}{abs(lat):02d}/{tile_name}.hgt.gz"
        gz_path = os.path.join(SRTM_DIR, f"{tile_name}.hgt.gz")
        hgt_path = os.path.join(SRTM_DIR, f"{tile_name}.hgt")

        print(f"\n--- Tile: {tile_name} ---")
        
        # Download compressed tile
        if download_file(url, gz_path, f"SRTM tile {tile_name}"):
            # Decompress
            if decompress_gzip(gz_path, hgt_path):
                success_count += 1
            else:
                fail_count += 1
        else:
            fail_count += 1
        
        time.sleep(0.5)  # Be polite to AWS

    print(f"\n{'=' * 60}")
    print(f"SRTM Download Summary: {success_count} OK, {fail_count} failed")
    print(f"Files saved to: {SRTM_DIR}")
    print(f"{'=' * 60}\n")
    return fail_count == 0


def download_viirs():
    """
    Download VIIRS Nighttime Lights data.
    
    Strategy: Try multiple sources in order of preference.
    1. Figshare India sub-district dataset (pre-processed, smaller)
    2. EOG direct tile links (if known)
    3. Fall back to instructions for manual download
    """
    print("=" * 60)
    print("VIIRS Nighttime Lights")
    print("=" * 60)
    print()

    # --- Approach 1: Try Figshare India-specific dataset ---
    # This is a pre-processed India nighttime lights dataset
    figshare_url = "https://ndownloader.figshare.com/files/43990968"
    figshare_dest = os.path.join(VIIRS_DIR, "india_nightlights_figshare.zip")
    
    print("[Attempt 1] Figshare - India sub-district nightlights dataset")
    if download_file(figshare_url, figshare_dest, "Figshare India Nightlights"):
        print("  [OK] Figshare download succeeded!")
        print("  Note: This is pre-aggregated data. Extract the zip to use.")
        return True

    # --- Approach 2: Try ISRO Bhuvan NTL ---
    print("\n[Attempt 2] Trying ISRO Bhuvan India nighttime lights...")
    bhuvan_url = "https://bhuvan-vec3.nrsc.gov.in/bhuvan/bhuvan/bhuvan_ntl.php"
    print(f"  Bhuvan is a web portal, not a direct download.")
    print(f"  URL: {bhuvan_url}")

    # --- Approach 3: Try EOG annual composite ---
    # EOG has specific URLs for their data, but they require login now
    # However, they have an API that sometimes works
    print("\n[Attempt 3] Trying EOG data API...")
    
    # Try the EOG API for India bbox clip
    eog_api_url = (
        "https://eogdata.mines.edu/nighttime_light/annual/v22/2023/"
        "VNL_v22_npp-j01_2023_global_vcmslcfg_c202402081600.average_masked.dat.tif.gz"
    )
    eog_dest = os.path.join(VIIRS_DIR, "viirs_2023_global.tif.gz")
    
    print("  Note: EOG global file is ~2 GB and may require account.")
    if download_file(eog_api_url, eog_dest, "EOG Global VIIRS 2023"):
        print("  [OK] Global file downloaded! Will be clipped to India during processing.")
        return True

    # --- Approach 4: Generate synthetic nightlights from population ---
    print("\n" + "=" * 60)
    print("VIIRS: All direct downloads failed.")
    print()
    print("RECOMMENDED OPTIONS:")
    print()
    print("  Option A (EASIEST - Google Earth Engine, free):")
    print("  1. Go to: https://code.earthengine.google.com/")
    print("  2. Sign in with Google account (free)")
    print("  3. Paste this script:")
    print()
    print("     var india = ee.FeatureCollection('USDOS/LSIB_SIMPLE/2017')")
    print("       .filter(ee.Filter.eq('country_na', 'India'));")
    print("     var viirs = ee.ImageCollection('NOAA/VIIRS/DNB/ANNUAL_V22')")
    print("       .filterDate('2023-01-01', '2023-12-31')")
    print("       .first()")
    print("       .select('average');")
    print("     Export.image.toDrive({")
    print("       image: viirs.clip(india),")
    print("       description: 'viirs_india_2023',")
    print("       scale: 500,")
    print("       region: india.geometry(),")
    print("       maxPixels: 1e10")
    print("     });")
    print()
    print("  4. Click 'Run', then go to 'Tasks' tab and click 'Run'")
    print("  5. File exports to your Google Drive as 'viirs_india_2023.tif'")
    print("  6. Download and place in data/raw/viirs/")
    print()
    print("  Option B (FALLBACK):")
    print("  We'll generate a nightlight proxy from WorldPop population")
    print("  density during implementation. Not ideal but functional.")
    print()
    print("  Option C (EOG with account):")
    print("  1. Register free at: https://eogdata.mines.edu/products/vnl/")
    print("  2. Download VNL V2.2 -> 2023 -> average_masked")
    print("  3. Place the .tif in data/raw/viirs/")
    print("=" * 60)
    
    # Create a placeholder file indicating VIIRS needs manual action
    placeholder_path = os.path.join(VIIRS_DIR, "_README_VIIRS.txt")
    with open(placeholder_path, "w") as f:
        f.write("VIIRS nighttime lights data not yet downloaded.\n\n")
        f.write("EASIEST METHOD: Use Google Earth Engine (free):\n")
        f.write("1. Go to https://code.earthengine.google.com/\n")
        f.write("2. Run the script shown in the terminal output\n")
        f.write("3. Export the clipped India raster to Google Drive\n")
        f.write("4. Download the .tif file to this folder\n\n")
        f.write("ALTERNATIVE: Register at https://eogdata.mines.edu/products/vnl/\n")
        f.write("Download VNL V2.2 -> 2023 -> average_masked -> place .tif here\n")
    
    return False


def main():
    print()
    print("=" * 58)
    print("    X-Pand Geospatial Data Downloader")
    print("    Downloads SRTM elevation + VIIRS nighttime lights")
    print("    for Delhi, Mumbai, Bangalore")
    print("=" * 58)
    print()

    create_dirs()

    # Download SRTM
    srtm_ok = download_srtm()

    # Download VIIRS
    viirs_ok = download_viirs()

    # Summary
    print()
    print("=" * 58)
    print("  DOWNLOAD SUMMARY")
    print("-" * 58)
    srtm_status = "All tiles downloaded" if srtm_ok else "Some tiles failed"
    viirs_status = "Downloaded" if viirs_ok else "Manual step needed (see above)"
    print(f"  SRTM Elevation:    {srtm_status}")
    print(f"  VIIRS Nightlights: {viirs_status}")
    print("-" * 58)
    print(f"  Files saved to:")
    print(f"    SRTM:  data/raw/srtm/")
    print(f"    VIIRS: data/raw/viirs/")
    print("=" * 58)
    print()

    if not viirs_ok:
        print("NOTE: VIIRS needs manual download. Easiest: Google Earth Engine (free).")
        print("      See instructions above. Or we'll use population as a proxy.\n")

    return 0 if srtm_ok else 1


if __name__ == "__main__":
    sys.exit(main())
