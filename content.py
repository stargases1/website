"""
All website text and business details live in this one file.
Edit the values here, push to GitHub, and Render redeploys the site.

Lines marked  # CONFIRM  are placeholder values that still need to be
checked with Star Industrial Gases.
"""

BUSINESS = {
    "name": "Star Industrial Gases",
    "site_url": "https://starindustrialgases.in",   # the live domain, no trailing slash
    "city": "Kota",
    "phone_display": "095714 36929",
    "phone_tel": "+919571436929",
    "whatsapp": "919571436929",          # country code + number, no spaces or +
    "email": "",                          # add an email address to show it on the site
    "address_lines": [
        "A1, E-132, Road Number 5",
        "Indraprastha Industrial Area",
        "Kota, Rajasthan 324005",
    ],
    "map_query": "Star Industrial Gases, A1 E-132, Rd Number 5, Indraprastha Industrial Area, Kota, Rajasthan 324005",
    "hours": "Monday to Saturday, 9:00 am to 7:00 pm",                 # CONFIRM
    "service_area": "Kota city and nearby industrial areas",          # CONFIRM
}

# Note shown below the gas list.
GASES_NOTE = {
    "title": "Purity to suit your work",
    "text": "We supply each gas at the purity your application needs. Tell us the grade or specification when you order, and we'll match it.",
    "link_text": "Ask about purity on WhatsApp",
}

# Each gas: "specs" is a list of (label, [values]).
PRODUCTS = [
    {
        "id": "oxygen",
        "name": "Oxygen",
        "summary": "Industrial oxygen for gas cutting, welding and brazing.",
        "specs": [
            ("Cylinder size", ["7 m³ (47 L) cylinder"]),               # CONFIRM
        ],
        "uses": ["Gas cutting of steel", "Oxy-fuel welding and brazing", "Metal fabrication shops"],
    },
    {
        "id": "carbon-dioxide",
        "name": "Carbon dioxide",
        "summary": "CO₂ for MIG welding, beverages and fire extinguisher refilling.",
        "specs": [
            ("Cylinder size", ["30 kg cylinder"]),                     # CONFIRM
        ],
        "uses": ["MIG / CO₂ welding", "Soda and beverage dispensing", "Fire extinguisher refilling"],
    },
    {
        "id": "nitrogen",
        "name": "Nitrogen",
        "summary": "Inert nitrogen, as compressed gas or liquid, for purging, testing and cooling.",
        "specs": [
            ("Available as", ["Gas: 7 m³ (47 L) cylinder", "Liquid nitrogen"]),  # CONFIRM
        ],
        "uses": ["Pipeline purging and pressure testing", "Food packaging", "Liquid nitrogen for cooling and freezing"],
    },
    {
        "id": "argon",
        "name": "Argon",
        "summary": "Argon in three grades, for TIG welding through to laboratory work.",
        "specs": [
            ("Grades", ["Commercial", "Grade 1", "UHP (ultra high purity)"]),
            ("Cylinder size", ["7 m³ (47 L) cylinder"]),               # CONFIRM
        ],
        "uses": ["TIG welding", "Stainless steel and aluminium welding", "Laboratory and analytical use (UHP)"],
    },
    {
        "id": "dissolved-acetylene",
        "name": "Dissolved acetylene (DA)",
        "short_name": "DA",
        "summary": "Acetylene fuel gas for oxy-acetylene cutting, welding and heating.",
        "specs": [
            ("Supplied in", ["DA cylinders"]),                         # CONFIRM sizes
        ],
        "uses": ["Oxy-acetylene gas cutting", "Gas welding and brazing", "Heating and flame work"],
    },
    {
        "id": "bmcg",
        "name": "Commercial BMCG",
        "short_name": "BMCG",
        "summary": "Bharat Metal Cutting Gas: an LPG-based fuel gas for cutting and brazing, used in place of acetylene.",
        "specs": [
            ("Supplied in", ["BMCG cylinders"]),                       # CONFIRM sizes
        ],
        "uses": ["Oxy-fuel cutting of steel", "Brazing", "Heating and flame work"],
    },
    {
        "id": "gas-mixtures",
        "name": "Gas mixtures",
        "summary": "Shielding gas mixtures for cleaner, more consistent welds.",
        "specs": [
            ("Mixtures", ["Argon + CO₂", "Other blends on request"]),
        ],
        "uses": ["MIG welding of mild steel", "Stainless steel welding", "Mixtures made to your requirement"],
    },
    {
        "id": "nitrous-oxide",
        "name": "Nitrous oxide",
        "summary": "Nitrous oxide (N₂O) for medical, food and laboratory use.",
        "specs": [
            ("Supplied in", ["Nitrous oxide cylinders"]),              # CONFIRM sizes
        ],
        "uses": ["Anaesthesia in hospitals and dental clinics", "Whipped cream and food aerosols", "Laboratory and analytical use"],
    },
    {
        "id": "medical-gas",
        "name": "Medical gas",
        "summary": "Medical gas cylinders for hospitals, nursing homes and clinics.",
        "specs": [
            ("Supplied in", ["Medical gas cylinders"]),                # CONFIRM gases and sizes
        ],
        "uses": ["Hospitals and nursing homes", "Clinics and diagnostic centres", "Ambulance and emergency use"],
    },
]

INDUSTRIES = [
    ("Power plants", "Gases for maintenance, purging and testing."),
    ("Fertiliser and chemical plants", "Purging, blanketing and pressure testing."),
    ("Metal and steel industry", "Cutting, welding and processing of metals."),
    ("Fabrication and welding", "Workshops cutting, welding and joining steel."),
    ("Engineering and manufacturing", "Production units in Kota's industrial areas."),
    ("Food and beverage", "CO₂ for soda and nitrogen for packaging."),
    ("Fire safety", "CO₂ for refilling fire extinguishers."),
    ("Laboratories and institutes", "UHP argon and nitrogen for testing and research."),
]

# Client logos: save each file as static/img/clients/<slug>.png (or .svg / .jpg / .webp).
# Until a logo file exists, the client's name is shown instead.
# Third value: True shows the name under the logo (for logos that don't spell out the name).
CLIENTS = [
    ("dcm", "DCM", False),
    ("om-metals", "Om Metals", False),
    ("multimetals", "Multimetals", False),
    ("cfcl", "Chambal Fertilisers (CFCL)", True),
    ("kota-thermal", "Thermal (Kota)", False),
]

# Track License data (gases, serial numbers, license images) is in data/cylinders.json.
# Edit it from https://starindustrialgases.in/admin, or by hand (see cylinders.py for the rules).

# Address of the admin service on Render (no trailing slash). The /admin page sends logins and edits here.
ADMIN_API_URL = "https://star-industrial-gases-admin.onrender.com"   # CONFIRM once the service exists
