"""Configuration for the 56-Asset Global Futures Macro Cycle Position Engine."""

from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "outputs"
STATE_DIR = PROJECT_DIR / "state"
WEB_DIR = PROJECT_DIR / "web"
TERMINAL_VERSION = "v5.10.0"

for _d in (DATA_DIR, OUTPUT_DIR, STATE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# 3 Core Target ETFs (SOXX used as clean underlying proxy for SOXL)
TARGETS = ["SPY", "QQQ", "SOXX"]

# Forecast Horizons in Trading Days
HORIZONS = [5, 20, 200]

# Zone thresholds on 0..100 Forward Cycle Position scale
LOW_ZONE_MAX = 25.0    # <= 25: Low zone (favorable buy region)
HIGH_ZONE_MIN = 75.0   # >= 75: High zone (chase/overbought warning)

# History start date (2005 gives ~20+ years covering 2008, 2011, 2015, 2018, 2020, 2022, 2025/2026)
START_DATE = "2005-01-01"

# Finviz 56 Global Futures Universe + Targets & Volatility Term Structure
# Format: logical_name -> (sector, [primary_ticker, fallback_ticker_1, ...])
ASSET_UNIVERSE = {
    # --- Targets (3) ---
    "SPY": ("targets", ["SPY"]),
    "QQQ": ("targets", ["QQQ"]),
    "SOXX": ("targets", ["SOXX"]),

    # --- 1. Global Equity Indices (7) ---
    "SP500_FUT": ("equities", ["ES=F", "^GSPC"]),
    "NASDAQ_FUT": ("equities", ["NQ=F", "^NDX"]),
    "DJIA_FUT": ("equities", ["YM=F", "^DJI"]),
    "RUSSELL_FUT": ("equities", ["RTY=F", "^RUT", "IWM"]),
    "NIKKEI_FUT": ("equities", ["NKD=F", "^N225"]),
    "EUROSTOXX": ("equities", ["^STOXX50E", "FEZ"]),
    "DAX": ("equities", ["^GDAXI", "EWG"]),

    # --- 2. Energy (8) ---
    "WTI_OIL": ("energy", ["CL=F", "USO"]),
    "BRENT_OIL": ("energy", ["BZ=F", "BNO", "CL=F"]),
    "NAT_GAS": ("energy", ["NG=F", "UNG"]),
    "GASOLINE_RBOB": ("energy", ["RB=F", "UGA"]),
    "HEATING_OIL": ("energy", ["HO=F"]),
    "GASOIL": ("energy", ["HO=F"]),  # ICE Gasoil closely tracks NY Harbor ULSD/Heating Oil
    "URANIUM": ("energy", ["URA", "URNM", "CCJ"]),
    "COAL": ("energy", ["BTU", "ARCH", "KOL"]),  # Newcastle coal proxy via coal producers

    # --- 3. Metals: Precious & Industrial (8) ---
    "GOLD": ("precious_metals", ["GC=F", "GLD"]),
    "SILVER": ("precious_metals", ["SI=F", "SLV"]),
    "PLATINUM": ("precious_metals", ["PL=F", "PPLT"]),
    "PALLADIUM": ("precious_metals", ["PA=F", "PALL"]),
    "COPPER": ("industrial_metals", ["HG=F", "CPER"]),
    "ALUMINUM": ("industrial_metals", ["ALI=F", "AA"]),
    "STEEL_HRC": ("industrial_metals", ["SLX", "NUE", "STLD"]),
    "IRON_ORE": ("industrial_metals", ["VALE", "BHP", "RIO"]),

    # --- 4. Grains & Oilseeds (8) ---
    "CORN": ("grains", ["ZC=F", "CORN"]),
    "WHEAT": ("grains", ["ZW=F", "WEAT"]),
    "SOYBEANS": ("grains", ["ZS=F", "SOYB"]),
    "SOYBEAN_OIL": ("grains", ["ZL=F"]),
    "SOYBEAN_MEAL": ("grains", ["ZM=F"]),
    "OATS": ("grains", ["ZO=F"]),
    "ROUGH_RICE": ("grains", ["ZR=F"]),
    "CANOLA": ("grains", ["DBA"]),  # Broad agri fallback if ICE Canola unavailable

    # --- 5. Softs & Lumber (5) ---
    "COFFEE": ("softs", ["KC=F"]),
    "SUGAR": ("softs", ["SB=F", "CANE"]),
    "COCOA": ("softs", ["CC=F"]),
    "COTTON": ("softs", ["CT=F"]),
    "LUMBER": ("softs", ["LBR=F", "LBS=F", "WOOD"]),

    # --- 6. Meats / Livestock (3) ---
    "LIVE_CATTLE": ("livestock", ["LE=F"]),
    "FEEDER_CATTLE": ("livestock", ["GF=F"]),
    "LEAN_HOGS": ("livestock", ["HE=F"]),

    # --- 7. Rates & Bonds (8) ---
    "FED_FUNDS_30D": ("rates", ["ZQ=F", "SHY"]),
    "SOFR_3M": ("rates", ["SR3=F", "^IRX"]),
    "US_2Y_NOTE": ("rates", ["ZT=F", "SHY"]),
    "US_5Y_NOTE": ("rates", ["ZF=F", "IEI"]),
    "US_10Y_NOTE": ("rates", ["ZN=F", "IEF"]),
    "US_30Y_BOND": ("rates", ["ZB=F", "TLT"]),
    "US_ULTRA_BOND": ("rates", ["UB=F", "EDV", "TLT"]),
    "US_10Y_YIELD": ("rates", ["^TNX"]),

    # --- 8. FX, Volatility & Crypto (10) ---
    "USD_DXY": ("fx", ["DX-Y.NYB", "UUP"]),
    "EUR_FX": ("fx", ["6E=F", "EURUSD=X", "FXE"]),
    "JPY_FX": ("fx", ["6J=F", "JPY=X", "FXY"]),
    "GBP_FX": ("fx", ["6B=F", "GBPUSD=X", "FXB"]),
    "CHF_FX": ("fx", ["6S=F", "CHF=X", "FXF"]),
    "AUD_FX": ("fx", ["6A=F", "AUDUSD=X", "FXA"]),
    "CAD_FX": ("fx", ["6C=F", "CAD=X", "FXC"]),
    "VIX": ("volatility", ["^VIX"]),
    "VIX3M": ("volatility", ["^VIX3M", "^VXV"]),
    "BITCOIN": ("crypto", ["BTC-USD"]),
}

# Free FRED Public CSV Series (No API key required!)
FRED_SERIES = {
    "FRED_DGS2": "DGS2",                # 2-Year Treasury Constant Maturity Rate
    "FRED_DGS10": "DGS10",              # 10-Year Treasury Constant Maturity Rate
    "FRED_DGS3MO": "DGS3MO",            # 3-Month Treasury Yield
    "FRED_HY_OAS": "BAMLH0A0HYM2",      # ICE BofA US High Yield Index Option-Adjusted Spread
    "FRED_IG_OAS": "BAMLC0A0CM",        # ICE BofA US Corporate Index Option-Adjusted Spread
    "FRED_T10YIE": "T10YIE",            # 10-Year Breakeven Inflation Rate
    "FRED_FEDFUNDS": "DFF",             # Daily Effective Federal Funds Rate
}

SECTOR_NAMES = [
    "equities",
    "energy",
    "precious_metals",
    "industrial_metals",
    "grains",
    "softs",
    "livestock",
    "rates",
    "fx",
]
