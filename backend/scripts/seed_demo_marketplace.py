"""Idempotent seed script for TRACEX AI Industrial Demo Marketplace.

Creates:
- 1 Platform Admin account (is_platform_admin=true)
- 14 Demo Manufacturing & Industrial Company accounts (all capable of buying & selling)
- 12 Product Categories
- 54 Realistic Industrial Products with INR pricing, specs, inventory & category SVG images
- Saves generated demo credentials to Git-ignored `demo_credentials.json`
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import secrets
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from supabase import create_client
from app.core.config import get_settings

BUCKET = "tracex-product-images"

# 12 Categories with custom vector SVG artwork metadata
CATEGORIES: list[dict[str, str]] = [
    {"slug": "steel-metals", "name": "Steel and metals", "color": "#334155", "accent": "#94a3b8", "badge": "STEEL & METALS"},
    {"slug": "cement-construction", "name": "Cement and construction materials", "color": "#475569", "accent": "#cbd5e1", "badge": "CEMENT & CONST."},
    {"slug": "electrical-equipment", "name": "Electrical equipment", "color": "#1e3a8a", "accent": "#facc15", "badge": "ELECTRICAL"},
    {"slug": "motors-machinery", "name": "Motors and machinery", "color": "#0f766e", "accent": "#5eead4", "badge": "MOTORS & MACH."},
    {"slug": "pipes-fittings", "name": "Pipes and fittings", "color": "#0369a1", "accent": "#7dd3fc", "badge": "PIPES & FITTINGS"},
    {"slug": "fasteners-hardware", "name": "Fasteners and hardware", "color": "#3f3f46", "accent": "#d4d4d8", "badge": "FASTENERS"},
    {"slug": "chemicals-raw", "name": "Chemicals and raw materials", "color": "#4c1d95", "accent": "#c4b5fd", "badge": "CHEMICALS"},
    {"slug": "plastics-polymers", "name": "Plastics and polymers", "color": "#065f46", "accent": "#6ee7b7", "badge": "POLYMERS"},
    {"slug": "packaging-materials", "name": "Packaging materials", "color": "#92400e", "accent": "#fcd34d", "badge": "PACKAGING"},
    {"slug": "automotive-components", "name": "Automotive components", "color": "#991b1b", "accent": "#fca5a5", "badge": "AUTOMOTIVE"},
    {"slug": "industrial-tools", "name": "Industrial tools", "color": "#1e293b", "accent": "#fb923c", "badge": "TOOLS"},
    {"slug": "textile-raw", "name": "Textile raw materials", "color": "#831843", "accent": "#f9a8d4", "badge": "TEXTILES"},
]


def _category_svg(cat: dict[str, str], title: str) -> bytes:
    c1, c2, badge = cat["color"], cat["accent"], cat["badge"]
    slug = cat["slug"]
    # Distinct geometric industrial illustration per category
    if slug == "steel-metals":
        shape = f'<rect x="60" y="95" width="280" height="22" rx="4" fill="{c2}"/><rect x="60" y="128" width="280" height="22" rx="4" fill="#e2e8f0"/><rect x="60" y="161" width="280" height="22" rx="4" fill="{c2}"/>'
    elif slug == "cement-construction":
        shape = f'<rect x="90" y="85" width="100" height="115" rx="8" fill="{c2}"/><rect x="210" y="85" width="100" height="115" rx="8" fill="#e2e8f0"/><text x="140" y="150" text-anchor="middle" fill="{c1}" font-size="16" font-weight="bold">50KG</text><text x="260" y="150" text-anchor="middle" fill="{c1}" font-size="16" font-weight="bold">OPC</text>'
    elif slug == "electrical-equipment":
        shape = f'<rect x="115" y="75" width="170" height="130" rx="8" fill="{c2}"/><polygon points="210,95 180,140 205,140 190,180 230,130 205,130" fill="{c1}"/>'
    elif slug == "motors-machinery":
        shape = f'<circle cx="200" cy="140" r="55" fill="none" stroke="{c2}" stroke-width="14"/><circle cx="200" cy="140" r="22" fill="{c2}"/><rect x="130" y="185" width="140" height="16" rx="4" fill="#e2e8f0"/>'
    elif slug == "pipes-fittings":
        shape = f'<circle cx="135" cy="135" r="32" fill="none" stroke="{c2}" stroke-width="12"/><circle cx="215" cy="135" r="32" fill="none" stroke="#e2e8f0" stroke-width="12"/><circle cx="175" cy="170" r="32" fill="none" stroke="{c2}" stroke-width="12"/>'
    elif slug == "fasteners-hardware":
        shape = f'<polygon points="150,95 185,95 202,125 185,155 150,155 133,125" fill="{c2}"/><circle cx="167" cy="125" r="12" fill="{c1}"/><rect x="220" y="100" width="60" height="18" rx="3" fill="#e2e8f0"/><rect x="235" y="118" width="30" height="65" rx="3" fill="{c2}"/>'
    elif slug == "chemicals-raw":
        shape = f'<rect x="130" y="80" width="140" height="120" rx="14" fill="{c2}"/><rect x="130" y="115" width="140" height="12" fill="{c1}"/><rect x="130" y="155" width="140" height="12" fill="{c1}"/>'
    elif slug == "plastics-polymers":
        shape = f'<circle cx="150" cy="125" r="22" fill="{c2}"/><circle cx="205" cy="115" r="22" fill="#e2e8f0"/><circle cx="250" cy="145" r="22" fill="{c2}"/><circle cx="185" cy="165" r="22" fill="#a7f3d0"/>'
    elif slug == "packaging-materials":
        shape = f'<polygon points="120,105 200,75 280,105 280,185 200,210 120,185" fill="{c2}"/><line x1="200" y1="75" x2="200" y2="210" stroke="{c1}" stroke-width="3"/><line x1="120" y1="105" x2="280" y2="105" stroke="{c1}" stroke-width="3"/>'
    elif slug == "automotive-components":
        shape = f'<circle cx="200" cy="140" r="56" fill="{c2}"/><circle cx="200" cy="140" r="20" fill="{c1}"/><circle cx="170" cy="120" r="6" fill="{c1}"/><circle cx="230" cy="120" r="6" fill="{c1}"/><circle cx="200" cy="175" r="6" fill="{c1}"/>'
    elif slug == "industrial-tools":
        shape = f'<rect x="100" y="120" width="145" height="36" rx="8" fill="{c2}"/><rect x="235" y="105" width="60" height="66" rx="6" fill="#e2e8f0"/><circle cx="265" cy="138" r="14" fill="{c1}"/>'
    else:  # textile-raw
        shape = f'<polygon points="145,85 255,85 235,195 165,195" fill="{c2}"/><line x1="150" y1="115" x2="250" y2="115" stroke="{c1}" stroke-width="3"/><line x1="156" y1="145" x2="244" y2="145" stroke="{c1}" stroke-width="3"/><line x1="162" y1="175" x2="238" y2="175" stroke="{c1}" stroke-width="3"/>'

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 260" width="400" height="260">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{c1}"/>
      <stop offset="100%" stop-color="#0f172a"/>
    </linearGradient>
  </defs>
  <rect width="400" height="260" rx="14" fill="url(#bg)"/>
  <rect x="16" y="16" width="145" height="24" rx="12" fill="rgba(255,255,255,0.14)"/>
  <text x="88" y="32" text-anchor="middle" fill="#ffffff" font-family="system-ui,sans-serif" font-size="10" font-weight="700">{badge}</text>
  <rect x="315" y="16" width="69" height="24" rx="12" fill="rgba(250,204,21,0.2)"/>
  <text x="349" y="32" text-anchor="middle" fill="#fde047" font-family="system-ui,sans-serif" font-size="10" font-weight="700">DEMO</text>
  {shape}
  <text x="200" y="236" text-anchor="middle" fill="#f8fafc" font-family="system-ui,sans-serif" font-size="13" font-weight="600">{title[:38]}</text>
</svg>"""
    return svg.encode("utf-8")


def _logo_svg(initials: str, bg: str) -> bytes:
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" width="120" height="120">
  <rect width="120" height="120" rx="24" fill="{bg}"/>
  <text x="60" y="72" text-anchor="middle" fill="#ffffff" font-family="system-ui,sans-serif" font-size="40" font-weight="800">{initials}</text>
</svg>"""
    return svg.encode("utf-8")


DEMO_COMPANIES: list[dict[str, Any]] = [
    {
        "username": "bharat_steel_works",
        "name": "Bharat Precision Steel Works (Demo)",
        "initials": "BS",
        "color": "#1e293b",
        "industry": "Steel and metals",
        "description": "Integrated TMT rebar, hot-rolled coil, and structural steel manufacturer serving infrastructure and OEM buyers.",
        "gstin": "27DEMO0001A1Z5",
        "address": "Plot 14, MIDC Steel Zone, Kalamboli, Navi Mumbai, Maharashtra 410218",
        "city": "Navi Mumbai",
        "state": "Maharashtra",
        "pin_code": "410218",
        "email": "steel.demo@demo.example.com",
        "phone": "+91-90000-00101",
    },
    {
        "username": "deccan_cement_corp",
        "name": "Deccan Industrial Cement Ltd (Demo)",
        "initials": "DC",
        "color": "#475569",
        "industry": "Cement and construction materials",
        "description": "OPC 53, PPC, and ready-mix dry mortar producer for commercial and industrial construction projects.",
        "gstin": "36DEMO0002B1Z4",
        "address": "Survey 88, Cement Nagar Industrial Corridor, Nalgonda, Telangana 508204",
        "city": "Nalgonda",
        "state": "Telangana",
        "pin_code": "508204",
        "email": "cement.demo@demo.example.com",
        "phone": "+91-90000-00102",
    },
    {
        "username": "voltgrid_electricals",
        "name": "VoltGrid Electrical Systems (Demo)",
        "initials": "VG",
        "color": "#1e3a8a",
        "industry": "Electrical equipment",
        "description": "LT/HT switchgear panels, distribution transformers, and armored industrial power cables manufacturer.",
        "gstin": "24DEMO0003C1Z3",
        "address": "Phase III, GIDC Vatva, Ahmedabad, Gujarat 382445",
        "city": "Ahmedabad",
        "state": "Gujarat",
        "pin_code": "382445",
        "email": "electrical.demo@demo.example.com",
        "phone": "+91-90000-00103",
    },
    {
        "username": "kaveri_machinery",
        "name": "Kaveri Motors & Machinery (Demo)",
        "initials": "KM",
        "color": "#0f766e",
        "industry": "Motors and machinery",
        "description": "IE3/IE4 three-phase induction motors, centrifugal pumps, and industrial air compressors manufacturer.",
        "gstin": "33DEMO0004D1Z2",
        "address": "Avinashi Road Industrial Estate, Peelamedu, Coimbatore, Tamil Nadu 641004",
        "city": "Coimbatore",
        "state": "Tamil Nadu",
        "pin_code": "641004",
        "email": "machinery.demo@demo.example.com",
        "phone": "+91-90000-00104",
    },
    {
        "username": "apex_autocomp",
        "name": "Apex Auto Components Pvt Ltd (Demo)",
        "initials": "AA",
        "color": "#991b1b",
        "industry": "Automotive components",
        "description": "Precision CNC-machined brake rotors, transmission gears, and forged suspension linkages for commercial vehicles.",
        "gstin": "27DEMO0005E1Z1",
        "address": "Sector 7, Chakan Auto Cluster, Pune, Maharashtra 410501",
        "city": "Pune",
        "state": "Maharashtra",
        "pin_code": "410501",
        "email": "auto.demo@demo.example.com",
        "phone": "+91-90000-00105",
    },
    {
        "username": "indus_chem_labs",
        "name": "Indus Specialty Chemicals (Demo)",
        "initials": "IC",
        "color": "#4c1d95",
        "industry": "Chemicals and raw materials",
        "description": "Industrial solvents, caustic soda flakes, epoxy resins, and water-treatment chemical supplier.",
        "gstin": "24DEMO0006F1Z9",
        "address": "Plot 212, Ankleshwar GIDC Chemical Estate, Bharuch, Gujarat 393002",
        "city": "Bharuch",
        "state": "Gujarat",
        "pin_code": "393002",
        "email": "chemicals.demo@demo.example.com",
        "phone": "+91-90000-00106",
    },
    {
        "username": "polyform_polymers",
        "name": "PolyForm Plastics & Polymers (Demo)",
        "initials": "PF",
        "color": "#065f46",
        "industry": "Plastics and polymers",
        "description": "Virgin HDPE/PP granules, industrial crates, and injection-molded engineering plastic components.",
        "gstin": "07DEMO0007G1Z8",
        "address": "Block B, Bawana Industrial Area, New Delhi, Delhi 110039",
        "city": "New Delhi",
        "state": "Delhi",
        "pin_code": "110039",
        "email": "plastics.demo@demo.example.com",
        "phone": "+91-90000-00107",
    },
    {
        "username": "safepack_industrial",
        "name": "SafePack Industrial Packaging (Demo)",
        "initials": "SP",
        "color": "#92400e",
        "industry": "Packaging materials",
        "description": "7-ply heavy-duty corrugated export cartons, LLDPE stretch wrap, and PET strapping rolls.",
        "gstin": "29DEMO0008H1Z7",
        "address": "Peenya Industrial Area Phase II, Bengaluru, Karnataka 560058",
        "city": "Bengaluru",
        "state": "Karnataka",
        "pin_code": "560058",
        "email": "packaging.demo@demo.example.com",
        "phone": "+91-90000-00108",
    },
    {
        "username": "infrabuild_materials",
        "name": "InfraBuild Construction Supply (Demo)",
        "initials": "IB",
        "color": "#0369a1",
        "industry": "Pipes and fittings",
        "description": "GI/MS seamless pipes, uPVC pressure pipes, and industrial butterfly/gate valves distributor.",
        "gstin": "06DEMO0009I1Z6",
        "address": "IMT Manesar Sector 5, Gurugram, Haryana 122051",
        "city": "Gurugram",
        "state": "Haryana",
        "pin_code": "122051",
        "email": "pipes.demo@demo.example.com",
        "phone": "+91-90000-00109",
    },
    {
        "username": "surya_textile_mills",
        "name": "Surya Technical Textiles (Demo)",
        "initials": "ST",
        "color": "#831843",
        "industry": "Textile raw materials",
        "description": "Combed cotton yarn cones, high-tenacity polyester filament, and industrial canvas fabrics.",
        "gstin": "33DEMO0010J1Z5",
        "address": "SIDCO Textile Park, Tiruppur, Tamil Nadu 641604",
        "city": "Tiruppur",
        "state": "Tamil Nadu",
        "pin_code": "641604",
        "email": "textiles.demo@demo.example.com",
        "phone": "+91-90000-00110",
    },
    {
        "username": "titan_fabrication",
        "name": "Titan Engineering & Fabrication (Demo)",
        "initials": "TF",
        "color": "#3f3f46",
        "industry": "Fasteners and hardware",
        "description": "High-tensile 8.8/10.9 hex bolts, SS304 anchor fasteners, and custom sheet-metal enclosures.",
        "gstin": "27DEMO0011K1Z4",
        "address": "Bhosari MIDC Sector 10, Pune, Maharashtra 411026",
        "city": "Pune",
        "state": "Maharashtra",
        "pin_code": "411026",
        "email": "fabrication.demo@demo.example.com",
        "phone": "+91-90000-00111",
    },
    {
        "username": "omni_equip_dist",
        "name": "Omni Industrial Equipment Dist. (Demo)",
        "initials": "OE",
        "color": "#1e293b",
        "industry": "Industrial tools",
        "description": "Heavy-duty angle grinders, inverter welding machines, torque wrenches, and safety PPE kits.",
        "gstin": "19DEMO0012L1Z3",
        "address": "Howrah Industrial Estate, Kolkata, West Bengal 711101",
        "city": "Kolkata",
        "state": "West Bengal",
        "pin_code": "711101",
        "email": "tools.demo@demo.example.com",
        "phone": "+91-90000-00112",
    },
    {
        "username": "vanguard_alloys",
        "name": "Vanguard Alloys & Rolling Mills (Demo)",
        "initials": "VA",
        "color": "#334155",
        "industry": "Steel and metals",
        "description": "Cold-rolled stainless steel 304/316 sheets, aluminum extrusions, and brass rods.",
        "gstin": "21DEMO0013M1Z2",
        "address": "Kalinga Nagar Industrial Complex, Jajpur, Odisha 755026",
        "city": "Jajpur",
        "state": "Odisha",
        "pin_code": "755026",
        "email": "alloys.demo@demo.example.com",
        "phone": "+91-90000-00113",
    },
    {
        "username": "metro_process_pumps",
        "name": "Metro Process Pumps & Valves (Demo)",
        "initials": "MP",
        "color": "#0e7490",
        "industry": "Motors and machinery",
        "description": "Multistage boiler feed pumps, chemical dosing pumps, and pneumatic actuators.",
        "gstin": "24DEMO0014N1Z1",
        "address": "Makarpura GIDC, Vadodara, Gujarat 390010",
        "city": "Vadodara",
        "state": "Gujarat",
        "pin_code": "390010",
        "email": "pumps.demo@demo.example.com",
        "phone": "+91-90000-00114",
    },
]

# 54 realistic industrial products across 12 categories and 14 demo companies
# tuple: (company_username, category_slug, name, unit, price_inr, stock, moq, method, lead_days, specs_dict, desc)
DEMO_PRODUCTS: list[tuple[str, str, str, str, float, float, float, str, int, dict[str, Any], str]] = [
    # Steel and metals (6)
    ("bharat_steel_works", "steel-metals", "Fe-550D TMT Reinforcement Steel Bars (12mm)", "MT", 56500.0, 240, 1, "both", 4, {"grade": "Fe-550D", "diameter": "12mm", "length": "12m", "standard": "IS 1786"}, "Demo listing: High-ductility seismic-resistant TMT rebar bundles for industrial civil foundations."),
    ("bharat_steel_works", "steel-metals", "Fe-550D TMT Reinforcement Steel Bars (16mm)", "MT", 56200.0, 180, 1, "both", 4, {"grade": "Fe-550D", "diameter": "16mm", "length": "12m", "standard": "IS 1786"}, "Demo listing: Structural 16mm TMT reinforcement bars with uniform rib geometry."),
    ("bharat_steel_works", "steel-metals", "Hot Rolled Mild Steel Plates (8mm)", "MT", 59800.0, 95, 1, "rfq", 6, {"grade": "IS 2062 E250", "thickness": "8mm", "width": "1500mm"}, "Demo listing: Heavy structural HR mild steel plates for fabrication and chassis work."),
    ("vanguard_alloys", "steel-metals", "SS 304 Cold Rolled Stainless Steel Sheets (2mm)", "Sheet", 4850.0, 450, 1, "direct_purchase", 3, {"grade": "AISI 304", "finish": "2B", "size": "1250x2500mm"}, "Demo listing: Corrosion-resistant food-grade and pharma-grade SS 304 sheets."),
    ("vanguard_alloys", "steel-metals", "6061-T6 Extruded Aluminum Flat Bars", "Kg", 345.0, 1500, 1, "direct_purchase", 3, {"alloy": "6061-T6", "size": "50x10mm", "tensile": "310 MPa"}, "Demo listing: Precision-extruded aerospace and automation aluminum flat bars."),
    ("vanguard_alloys", "steel-metals", "IS 2062 Structural I-Beam ISMB 200", "MT", 61400.0, 70, 1, "both", 5, {"section": "ISMB 200", "length": "12m", "grade": "E250A"}, "Demo listing: Hot-rolled structural I-beams for factory sheds and mezzanine floors."),

    # Cement and construction materials (4)
    ("deccan_cement_corp", "cement-construction", "OPC 53 Grade Industrial Cement (50 kg Bag)", "Bag", 395.0, 5000, 1, "direct_purchase", 2, {"grade": "OPC 53", "weight": "50 kg", "standard": "IS 12269"}, "Demo listing: High early-strength Ordinary Portland Cement for precast and RCC works."),
    ("deccan_cement_corp", "cement-construction", "PPC Pozzolana Portland Cement (50 kg Bag)", "Bag", 365.0, 6200, 1, "both", 2, {"grade": "PPC", "weight": "50 kg", "standard": "IS 1489"}, "Demo listing: Low-heat durable PPC cement ideal for marine and mass concrete structures."),
    ("deccan_cement_corp", "cement-construction", "Non-Shrink Precision Grout Mortar (25 kg)", "Bag", 720.0, 800, 1, "direct_purchase", 3, {"compressive_strength": "65 MPa", "pack": "25 kg"}, "Demo listing: Free-flowing cementitious grout for heavy machinery baseplates."),
    ("deccan_cement_corp", "cement-construction", "Autoclaved Aerated Concrete (AAC) Blocks 600x200x150mm", "Piece", 68.0, 12000, 1, "both", 4, {"density": "600 kg/m3", "dimensions": "600x200x150mm"}, "Demo listing: Lightweight thermal-insulating AAC masonry blocks for industrial walls."),

    # Electrical equipment (5)
    ("voltgrid_electricals", "electrical-equipment", "415V 3-Phase MCC Electrical Control Panel (100A)", "Unit", 48500.0, 24, 1, "both", 10, {"voltage": "415V AC", "ip_rating": "IP54", "busbar": "Copper 100A"}, "Demo listing: Modular Motor Control Center panel with overload and short-circuit protection."),
    ("voltgrid_electricals", "electrical-equipment", "11kV/433V 250 kVA Oil-Cooled Distribution Transformer", "Unit", 385000.0, 6, 1, "rfq", 18, {"rating": "250 kVA", "cooling": "ONAN", "standard": "IS 1180"}, "Demo listing: BIS-compliant energy-efficient distribution transformer for factory substations."),
    ("voltgrid_electricals", "electrical-equipment", "4-Core 16 sqmm XLPE Armored Power Cable (100m)", "Coil", 29400.0, 65, 1, "direct_purchase", 3, {"cores": 4, "area": "16 sqmm", "insulation": "XLPE", "armor": "GI Strip"}, "Demo listing: Heavy-duty underground armored copper/aluminum power distribution cable."),
    ("voltgrid_electricals", "electrical-equipment", "25 kVAR Automatic Power Factor Correction (APFC) Panel", "Unit", 36000.0, 18, 1, "both", 7, {"rating": "25 kVAR", "stages": "6-Step", "controller": "Microprocessor"}, "Demo listing: Reduces reactive power penalties in industrial manufacturing plants."),
    ("voltgrid_electricals", "electrical-equipment", "150W High-Bay Industrial LED Luminaire (IP65)", "Unit", 3450.0, 320, 1, "direct_purchase", 2, {"wattage": "150W", "lumens": "21000 lm", "ip": "IP65"}, "Demo listing: Die-cast aluminum high-bay LED fixture for warehouses and shop floors."),

    # Motors and machinery (5)
    ("kaveri_machinery", "motors-machinery", "5 HP IE3 3-Phase Induction Electric Motor (1440 RPM)", "Unit", 19800.0, 55, 1, "direct_purchase", 3, {"power": "3.7 kW / 5 HP", "efficiency": "IE3", "frame": "112M"}, "Demo listing: Foot-mounted TEFC squirrel cage induction motor for conveyors and blowers."),
    ("kaveri_machinery", "motors-machinery", "15 HP IE3 3-Phase Heavy-Duty Electric Motor", "Unit", 46500.0, 28, 1, "both", 5, {"power": "11 kW / 15 HP", "efficiency": "IE3", "mount": "B3 Foot"}, "Demo listing: High-torque cast-iron industrial motor with Class F insulation."),
    ("kaveri_machinery", "motors-machinery", "10 HP Rotary Screw Air Compressor (10 Bar)", "Unit", 142000.0, 12, 1, "rfq", 8, {"cfm": "42 CFM", "pressure": "10 Bar", "tank": "300L"}, "Demo listing: Energy-saving continuous-duty rotary screw air compressor for CNC shops."),
    ("metro_process_pumps", "motors-machinery", "3 HP Stainless Steel Multistage Centrifugal Water Pump", "Unit", 24900.0, 40, 1, "direct_purchase", 4, {"flow": "12 m3/hr", "head": "45m", "impeller": "SS 304"}, "Demo listing: Vertical multistage booster and boiler-feed industrial water pump."),
    ("metro_process_pumps", "motors-machinery", "PP Diaphragm Chemical Dosing Pump (50 LPH)", "Unit", 16400.0, 35, 1, "both", 4, {"flow": "50 LPH", "pressure": "7 Bar", "wetted_parts": "PP/PTFE"}, "Demo listing: Precision metering pump for effluent treatment and process dosing."),

    # Pipes and fittings (4)
    ("infrabuild_materials", "pipes-fittings", "ASTM A106 Gr.B Seamless Carbon Steel Pipe (4-inch, 6m)", "Length", 8900.0, 220, 1, "both", 4, {"size": "4 inch NB", "schedule": "SCH 40", "length": "6m"}, "Demo listing: High-pressure seamless carbon steel line pipe for steam and oil lines."),
    ("infrabuild_materials", "pipes-fittings", "Heavy-Duty Galvanized Iron (GI) Pipe 2-inch Class C", "Length", 3650.0, 400, 1, "direct_purchase", 2, {"size": "50mm NB", "class": "Class C", "length": "6m"}, "Demo listing: Hot-dip galvanized steel pipe for fire-fighting and utility water headers."),
    ("infrabuild_materials", "pipes-fittings", "uPVC Schedule 80 Industrial Pressure Pipe (3-inch, 6m)", "Length", 1850.0, 600, 1, "direct_purchase", 2, {"size": "3 inch", "schedule": "SCH 80", "pressure": "PN 16"}, "Demo listing: Chemical-resistant uPVC pressure piping for process water lines."),
    ("infrabuild_materials", "pipes-fittings", "Wafer-Type Cast Iron Butterfly Valve (100mm PN16)", "Unit", 3200.0, 140, 1, "direct_purchase", 3, {"size": "DN100", "disc": "SS 304", "seat": "EPDM"}, "Demo listing: Lever-operated industrial butterfly valve for water and HVAC lines."),

    # Fasteners and hardware (4)
    ("titan_fabrication", "fasteners-hardware", "High-Tensile 8.8 Hex Bolts M16 x 60mm (Box of 50)", "Box", 1450.0, 350, 1, "direct_purchase", 2, {"grade": "8.8", "size": "M16x60", "finish": "Black Oxide"}, "Demo listing: Structural DIN 933 hex bolts with matching nuts and spring washers."),
    ("titan_fabrication", "fasteners-hardware", "SS 304 Hex Head Anchor Fasteners M12 x 100mm (Pack of 25)", "Pack", 1680.0, 280, 1, "direct_purchase", 2, {"material": "SS 304", "size": "M12x100", "type": "Sleeve Anchor"}, "Demo listing: Corrosion-proof concrete wedge anchor bolts for machinery mounting."),
    ("titan_fabrication", "fasteners-hardware", "IP66 Powder-Coated Sheet Metal Junction Enclosure (400x300x200)", "Unit", 2850.0, 110, 1, "both", 4, {"material": "CRCA 1.6mm", "ip": "IP66", "size": "400x300x200mm"}, "Demo listing: Wall-mountable industrial control enclosure with mounting plate."),
    ("titan_fabrication", "fasteners-hardware", "Hot-Dip Galvanized Cable Tray Perforated 300x50mm (2.5m)", "Length", 1120.0, 500, 1, "both", 3, {"width": "300mm", "thickness": "1.6mm", "length": "2.5m"}, "Demo listing: Pre-punched GI cable tray for factory overhead power routing."),

    # Chemicals and raw materials (4)
    ("indus_chem_labs", "chemicals-raw", "Caustic Soda Flakes 99% Technical Grade (50 kg Bag)", "Bag", 2750.0, 420, 1, "both", 3, {"purity": "99%", "cas": "1310-73-2", "pack": "50 kg HDPE Bag"}, "Demo listing: Industrial sodium hydroxide flakes for ETP, textile, and paper processing."),
    ("indus_chem_labs", "chemicals-raw", "Industrial Epoxy Resin (200 kg Drum)", "Drum", 49500.0, 45, 1, "rfq", 5, {"viscosity": "11000 cPs", "pack": "200 kg MS Drum"}, "Demo listing: Bisphenol-A liquid epoxy resin for industrial coatings and composites."),
    ("indus_chem_labs", "chemicals-raw", "Isopropyl Alcohol (IPA) 99.9% Purity (200L Drum)", "Drum", 24800.0, 60, 1, "both", 3, {"purity": "99.9%", "pack": "200L Drum"}, "Demo listing: High-purity industrial degreasing and electronics cleaning solvent."),
    ("indus_chem_labs", "chemicals-raw", "Poly Aluminium Chloride (PAC) Water Treatment Grade (25 kg)", "Bag", 950.0, 700, 1, "direct_purchase", 2, {"al2o3": "30%", "form": "Yellow Powder", "pack": "25 kg"}, "Demo listing: Fast-flocculating coagulant for industrial effluent and STP plants."),

    # Plastics and polymers (4)
    ("polyform_polymers", "plastics-polymers", "Virgin HDPE Blow Molding Granules (25 kg Bag)", "Bag", 3150.0, 600, 1, "both", 3, {"mfi": "0.35 g/10min", "density": "0.954 g/cm3", "pack": "25 kg"}, "Demo listing: High-molecular-weight HDPE resin pellets for industrial drums and jerrycans."),
    ("polyform_polymers", "plastics-polymers", "Polypropylene (PP) Homopolymer Injection Grade (25 kg Bag)", "Bag", 2980.0, 550, 1, "direct_purchase", 3, {"mfi": "12 g/10min", "pack": "25 kg"}, "Demo listing: Virgin PP granules for automotive trims, crates, and rigid packaging."),
    ("polyform_polymers", "plastics-polymers", "Heavy-Duty Perforated Industrial Plastic Crate (600x400x320)", "Piece", 640.0, 900, 1, "direct_purchase", 2, {"capacity": "60 Liters", "material": "Virgin HDPE", "load": "35 kg"}, "Demo listing: Stackable material-handling crate for warehouse and assembly lines."),
    ("polyform_polymers", "plastics-polymers", "UHMW-PE Wear Strip & Guide Rail Profile (2m)", "Length", 1420.0, 260, 1, "direct_purchase", 4, {"material": "UHMW-PE", "color": "Green", "length": "2m"}, "Demo listing: Low-friction conveyor guide rail profile for bottling and packaging lines."),

    # Packaging materials (4)
    ("safepack_industrial", "packaging-materials", "7-Ply Heavy-Duty Corrugated Export Carton 600x400x400mm (Pack of 20)", "Pack", 2240.0, 300, 1, "direct_purchase", 2, {"ply": "7-Ply Kraft", "burst_factor": "22 BF", "qty": "20 Boxes"}, "Demo listing: Crush-resistant export shipping cartons for heavy engineering parts."),
    ("safepack_industrial", "packaging-materials", "LLDPE Machine-Grade Stretch Wrap Film (500mm x 1500m)", "Roll", 1950.0, 480, 1, "direct_purchase", 2, {"thickness": "23 micron", "width": "500mm", "stretch": "250%"}, "Demo listing: High-clarity puncture-resistant pallet wrapping stretch film."),
    ("safepack_industrial", "packaging-materials", "Heavy-Duty PET Strapping Roll 16mm x 1000m", "Roll", 2650.0, 210, 1, "direct_purchase", 2, {"width": "16mm", "break_load": "480 kg", "length": "1000m"}, "Demo listing: Embossed green polyester strapping for steel coils and palletized loads."),
    ("safepack_industrial", "packaging-materials", "4-Way Euro Plastic Export Pallet (1200x800mm)", "Piece", 1780.0, 350, 1, "both", 3, {"static_load": "3000 kg", "dynamic_load": "1000 kg"}, "Demo listing: ISPM-15 exempt hygienic recycled HDPE export pallet."),

    # Automotive components (5)
    ("apex_autocomp", "automotive-components", "CNC-Machined Ventilated Disc Brake Rotor (Commercial)", "Piece", 3450.0, 180, 1, "both", 4, {"material": "GG25 Cast Iron", "diameter": "320mm", "balance": "Dynamic"}, "Demo listing: Precision-balanced ventilated brake rotor for light commercial vehicles."),
    ("apex_autocomp", "automotive-components", "Case-Hardened Helical Transmission Gear Set", "Set", 7850.0, 90, 1, "rfq", 7, {"material": "20MnCr5", "hardness": "58-62 HRC", "module": "3.5"}, "Demo listing: Ground helical gear pair for industrial gearboxes and commercial axles."),
    ("apex_autocomp", "automotive-components", "Forged Alloy Steel Tie-Rod End Assembly", "Piece", 1290.0, 320, 1, "direct_purchase", 3, {"material": "42CrMo4", "thread": "M20x1.5"}, "Demo listing: Heavy-duty steering linkage tie-rod assembly with dust boot."),
    ("apex_autocomp", "automotive-components", "Heavy-Duty Rubber-to-Metal Engine Mount", "Piece", 890.0, 400, 1, "direct_purchase", 3, {"shore_hardness": "65 Shore A", "load": "450 kg"}, "Demo listing: Vibration-damping anti-shear mount for diesel engines and gensets."),
    ("apex_autocomp", "automotive-components", "24V 90A Heavy Commercial Alternator Assembly", "Unit", 9400.0, 45, 1, "both", 5, {"voltage": "24V", "output": "90A", "pulley": "8-Groove"}, "Demo listing: Brushless heavy-duty alternator for commercial trucks and earthmovers."),

    # Industrial tools (5)
    ("omni_equip_dist", "industrial-tools", "2400W Heavy-Duty 230mm Industrial Angle Grinder", "Unit", 6850.0, 85, 1, "direct_purchase", 2, {"power": "2400W", "disc": "230mm", "rpm": "6500 RPM"}, "Demo listing: High-overload industrial angle grinder for foundry and weld-prep work."),
    ("omni_equip_dist", "industrial-tools", "400A 3-Phase IGBT Inverter Arc Welding Machine", "Unit", 28500.0, 30, 1, "both", 3, {"current": "40-400A", "duty_cycle": "60%", "input": "415V 3-Ph"}, "Demo listing: Industrial IGBT MMA/TIG welding inverter with hot-start and arc-force."),
    ("omni_equip_dist", "industrial-tools", "1/2-inch Drive Digital Torque Wrench (20-200 Nm)", "Unit", 8900.0, 50, 1, "direct_purchase", 2, {"range": "20-200 Nm", "accuracy": "+/- 2%"}, "Demo listing: Calibrated digital torque wrench with audible/LED target alert."),
    ("omni_equip_dist", "industrial-tools", "3-Ton Hydraulic Pallet Truck (550x1150mm)", "Unit", 21500.0, 22, 1, "both", 4, {"capacity": "3000 kg", "wheels": "PU Tandem"}, "Demo listing: Heavy-duty warehouse hand pallet jack with overload bypass valve."),
    ("omni_equip_dist", "industrial-tools", "Industrial PPE Safety Kit (Helmet, Goggles, Gloves, Vest)", "Set", 1150.0, 500, 1, "direct_purchase", 2, {"standard": "IS 2925 / EN 397", "pack": "Complete 4-pc Set"}, "Demo listing: Factory floor personal protective equipment bundle for plant personnel."),

    # Textile raw materials (4)
    ("surya_textile_mills", "textile-raw", "40s Combed Cotton Ring-Spun Yarn Cones (50 kg Carton)", "Carton", 16200.0, 150, 1, "both", 4, {"count": "40s Ne", "csp": "2600+", "pack": "50 kg"}, "Demo listing: Contamination-controlled 100% combed cotton hosiery and weaving yarn."),
    ("surya_textile_mills", "textile-raw", "150D/48F High-Tenacity Polyester DTY Yarn (30 kg)", "Carton", 4950.0, 220, 1, "direct_purchase", 3, {"denier": "150D/48F", "luster": "Semi-Dull"}, "Demo listing: Uniform-dyeability textured polyester filament yarn for technical fabrics."),
    ("surya_textile_mills", "textile-raw", "450 GSM Waterproof Industrial Cotton Canvas Roll (50m)", "Roll", 14500.0, 65, 1, "both", 5, {"gsm": "450 GSM", "width": "60 inch", "length": "50m"}, "Demo listing: Wax-treated heavy-duty tarpaulin and industrial cover canvas."),
    ("surya_textile_mills", "textile-raw", "Non-Woven Spunbond Geotextile Fabric 200 GSM (100m Roll)", "Roll", 11800.0, 80, 1, "rfq", 5, {"gsm": "200 GSM", "width": "2m", "length": "100m"}, "Demo listing: UV-stabilized polypropylene geotextile for road and drainage filtration."),
]


def _get_or_create_auth_user(
    sb,
    email: str,
    full_name: str,
    password: str,
    existing_by_email: dict[str, Any],
    is_platform_admin: bool = False,
) -> tuple[str, bool]:
    if email in existing_by_email:
        uid = str(existing_by_email[email].id)
        update_payload: dict[str, Any] = {}
        if is_platform_admin:
            update_payload["app_metadata"] = {"is_platform_admin": True}
        # Sync demo password only for @demo.example.com accounts when not yet persisted
        if email.endswith("@demo.example.com") and password:
            update_payload["password"] = password
        if update_payload:
            sb.auth.admin.update_user_by_id(uid, update_payload)
        return uid, False

    payload: dict[str, Any] = {
        "email": email,
        "password": password,
        "email_confirm": True,
        "user_metadata": {"full_name": full_name, "is_demo": True},
    }
    if is_platform_admin:
        payload["app_metadata"] = {"is_platform_admin": True}
    created = sb.auth.admin.create_user(payload)
    return str(created.user.id), True


def main() -> None:
    settings = get_settings()
    if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_ROLE_KEY:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in backend/.env")

    sb = create_client(settings.SUPABASE_URL, settings.SUPABASE_SERVICE_ROLE_KEY)
    base_url = settings.SUPABASE_URL.rstrip("/")

    # 1. Load existing Auth users (never reset real user passwords)
    all_users = sb.auth.admin.list_users()
    existing_by_email = {str(u.email).lower(): u for u in all_users if u.email}

    creds_path = Path(__file__).resolve().parents[2] / "demo_credentials.json"
    existing_creds: dict[str, Any] = {}
    if creds_path.exists():
        try:
            existing_creds = json.loads(creds_path.read_text(encoding="utf-8"))
        except Exception:
            existing_creds = {}

    saved_passwords: dict[str, str] = {}
    if existing_creds.get("platform_admin", {}).get("email"):
        saved_passwords[existing_creds["platform_admin"]["email"]] = existing_creds["platform_admin"].get("password", "")
    for c in existing_creds.get("demo_companies", []):
        if c.get("email") and c.get("password"):
            saved_passwords[c["email"]] = c["password"]

    # 2. Platform Admin account
    admin_email = "admin@demo.example.com"
    admin_pw = saved_passwords.get(admin_email) or f"TracexAdmin!{secrets.token_hex(4)}"
    admin_uid, _ = _get_or_create_auth_user(
        sb, admin_email, "TRACEX Platform Admin (Demo)", admin_pw, existing_by_email, is_platform_admin=True
    )

    # Ensure Platform Admin also has an organization membership so AppShell loads cleanly
    admin_org_res = sb.table("organizations").select("id").eq("username", "tracex_platform_admin").execute().data or []
    if admin_org_res:
        admin_org_id = str(admin_org_res[0]["id"])
    else:
        admin_org_id = str(
            sb.table("organizations")
            .insert(
                {
                    "name": "TRACEX Platform Administration (Demo)",
                    "username": "tracex_platform_admin",
                    "gstin": "27DEMO0000A1Z0",
                    "address": "TRACEX Admin HQ, Mumbai, Maharashtra",
                    "created_by": admin_uid,
                    "is_demo": True,
                    "is_active": True,
                }
            )
            .execute()
            .data[0]["id"]
        )
        sb.table("organization_members").upsert(
            {"organization_id": admin_org_id, "user_id": admin_uid, "role": "owner"},
            on_conflict="organization_id,user_id",
        ).execute()

    # 3. Upload 12 Category SVGs to tracex-product-images
    cat_image_urls: dict[str, str] = {}
    cat_ids: dict[str, str] = {}
    existing_cats = {
        str(c["name"]).lower(): str(c["id"])
        for c in (sb.table("product_categories").select("id, name").execute().data or [])
    }

    for cat in CATEGORIES:
        slug = cat["slug"]
        cname = cat["name"]
        if cname.lower() in existing_cats:
            cat_ids[slug] = existing_cats[cname.lower()]
        else:
            ins = sb.table("product_categories").insert({"name": cname, "slug": slug}).execute()
            cat_ids[slug] = str(ins.data[0]["id"])

        svg_bytes = _category_svg(cat, cname)
        path = f"seed/categories/{slug}.svg"
        sb.storage.from_(BUCKET).upload(path, svg_bytes, {"content-type": "image/svg+xml", "upsert": "true"})
        cat_image_urls[slug] = f"{base_url}/storage/v1/object/public/{BUCKET}/{path}"

    # 4. Create 14 Demo Companies
    company_map: dict[str, dict[str, str]] = {}
    demo_creds_list: list[dict[str, str]] = []

    for comp in DEMO_COMPANIES:
        email = comp["email"].lower()
        pw = saved_passwords.get(email) or f"DemoBiz!{secrets.token_hex(4)}"
        uid, _ = _get_or_create_auth_user(sb, email, comp["name"], pw, existing_by_email, is_platform_admin=False)

        # Upload logo SVG
        logo_path = f"seed/logos/{comp['username']}.svg"
        sb.storage.from_(BUCKET).upload(
            logo_path,
            _logo_svg(comp["initials"], comp["color"]),
            {"content-type": "image/svg+xml", "upsert": "true"},
        )
        logo_url = f"{base_url}/storage/v1/object/public/{BUCKET}/{logo_path}"

        org_rows = sb.table("organizations").select("id").eq("username", comp["username"]).execute().data or []
        if org_rows:
            org_id = str(org_rows[0]["id"])
            sb.table("organizations").update(
                {"name": comp["name"], "gstin": comp["gstin"], "address": comp["address"], "is_demo": True, "is_active": True}
            ).eq("id", org_id).execute()
        else:
            org_id = str(
                sb.table("organizations")
                .insert(
                    {
                        "name": comp["name"],
                        "username": comp["username"],
                        "gstin": comp["gstin"],
                        "address": comp["address"],
                        "created_by": uid,
                        "is_demo": True,
                        "is_active": True,
                    }
                )
                .execute()
                .data[0]["id"]
            )

        sb.table("organization_members").upsert(
            {"organization_id": org_id, "user_id": uid, "role": "owner"},
            on_conflict="organization_id,user_id",
        ).execute()

        prof_rows = sb.table("business_profiles").select("id").eq("organization_id", org_id).execute().data or []
        prof_payload = {
            "organization_id": org_id,
            "company_name": comp["name"],
            "logo_url": logo_url,
            "description": comp["description"],
            "business_roles": ["buyer", "seller", "manufacturer"],
            "business_category": comp["industry"],
            "industry": comp["industry"],
            "registered_address": comp["address"],
            "city": comp["city"],
            "state": comp["state"],
            "pin_code": comp["pin_code"],
            "contact_email": email,
            "contact_phone": comp["phone"],
            "gstin": comp["gstin"],
            "verification_status": "demo",
            "is_discoverable": True,
            "is_demo": True,
        }
        if prof_rows:
            sb.table("business_profiles").update(prof_payload).eq("organization_id", org_id).execute()
        else:
            sb.table("business_profiles").insert(prof_payload).execute()

        wh_rows = sb.table("warehouses").select("id").eq("organization_id", org_id).limit(1).execute().data or []
        if wh_rows:
            wh_id = str(wh_rows[0]["id"])
        else:
            wh_id = str(
                sb.table("warehouses")
                .insert(
                    {
                        "organization_id": org_id,
                        "name": f"{comp['city']} Main Plant Warehouse",
                        "code": f"WH-{comp['initials']}",
                        "city": comp["city"],
                        "state": comp["state"],
                    }
                )
                .execute()
                .data[0]["id"]
            )

        company_map[comp["username"]] = {"org_id": org_id, "uid": uid, "wh_id": wh_id, "name": comp["name"], "city": comp["city"]}
        demo_creds_list.append(
            {
                "company_name": comp["name"],
                "username": comp["username"],
                "industry": comp["industry"],
                "email": email,
                "password": pw,
                "role": "DEMO_BUYER_AND_SELLER",
                "organization_id": org_id,
            }
        )

    # 5. Create/Upsert 54 Demo Products with per-product SVG images & inventory
    cat_lookup = {c["slug"]: c for c in CATEGORIES}
    product_count = 0
    for idx, (comp_user, cat_slug, name, unit, price, stock, moq, method, lead_days, specs, desc) in enumerate(DEMO_PRODUCTS, start=1):
        comp_info = company_map[comp_user]
        sku = f"DEMO-IND-{idx:03d}"

        # Upload product-specific SVG with product title
        prod_svg = _category_svg(cat_lookup[cat_slug], name)
        prod_img_path = f"seed/products/{sku.lower()}.svg"
        sb.storage.from_(BUCKET).upload(prod_img_path, prod_svg, {"content-type": "image/svg+xml", "upsert": "true"})
        prod_img_url = f"{base_url}/storage/v1/object/public/{BUCKET}/{prod_img_path}"

        prod_payload = {
            "organization_id": comp_info["org_id"],
            "category_id": cat_ids[cat_slug],
            "sku": sku,
            "name": name,
            "description": desc,
            "industry": cat_lookup[cat_slug]["name"],
            "manufacturer": comp_info["name"],
            "brand": comp_info["name"].split(" ")[0],
            "material_type": cat_lookup[cat_slug]["name"],
            "specifications": specs,
            "unit": unit,
            "minimum_order_quantity": moq,
            "available_quantity": stock,
            "price": price,
            "currency": "INR",
            "tax_rate": 18,
            "lead_time_days": lead_days,
            "delivery_locations": ["Pan-India", comp_info["city"]],
            "image_urls": [prod_img_url],
            "purchase_method": method,
            "status": "published",
            "is_demo": True,
            "created_by": comp_info["uid"],
        }

        existing_p = (
            sb.table("products")
            .select("id")
            .eq("organization_id", comp_info["org_id"])
            .eq("sku", sku)
            .execute()
            .data
            or []
        )
        if existing_p:
            pid = str(existing_p[0]["id"])
            sb.table("products").update(prod_payload).eq("id", pid).execute()
        else:
            pid = str(sb.table("products").insert(prod_payload).execute().data[0]["id"])

        sb.table("inventory_balances").upsert(
            {
                "organization_id": comp_info["org_id"],
                "product_id": pid,
                "warehouse_id": comp_info["wh_id"],
                "available_qty": stock,
                "reserved_qty": 0,
            },
            on_conflict="organization_id,product_id,warehouse_id",
        ).execute()
        product_count += 1

    # 6. Write Git-ignored demo_credentials.json
    creds_doc = {
        "note": "TRACEX AI Demo Accounts (Git-ignored). Every company can both BUY and SELL.",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "platform_admin": {
            "email": admin_email,
            "password": admin_pw,
            "role": "PLATFORM_ADMIN",
            "admin_panel_url": "http://localhost:5173/admin/marketplace",
        },
        "demo_companies": demo_creds_list,
    }
    creds_path.write_text(json.dumps(creds_doc, indent=2), encoding="utf-8")
    print(f"Seed complete: 14 demo companies, {product_count} demo products, 1 platform admin.")
    print(f"Credentials saved to {creds_path}")


if __name__ == "__main__":
    main()
