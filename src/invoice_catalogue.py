"""Invented names for the synthetic invoices: products, vendors and addresses.

The product categories are the real ones from the event log. Everything else here is made up.
"""

# category -> (lowest and highest usual unit price in euros, unit, products, variants)
# Unit, products and variants are pairs: English, German
PIECE = ("pcs", "Stk")
KILO = ("kg", "kg")
LITRE = ("l", "l")

BAGS = [("25 kg bag", "Sack 25 kg"), ("500 kg big bag", "Big Bag 500 kg"), ("1,000 kg big bag", "Big Bag 1.000 kg")]
DRUMS = [("30 kg can", "Kanister 30 kg"), ("200 kg drum", "Fass 200 kg"), ("1,000 kg IBC", "IBC 1.000 kg")]
SIZES = [("1 l", "1 l"), ("2.5 l", "2,5 l"), ("5 l", "5 l"), ("10 l", "10 l")]

PRODUCTS = {
    "Biocides": (4, 15, KILO, [("In-can preservative", "Topfkonservierer"), ("Film preservative", "Filmkonservierer")], DRUMS),
    "Catalysts & Initiators": (5, 25, KILO, [("Curing catalyst", "Härtungskatalysator"), ("Peroxide initiator", "Peroxid-Initiator")], DRUMS),
    "Defoamers & Antifoams": (3, 10, KILO, [("Silicone-free defoamer", "Silikonfreier Entschäumer")], DRUMS),
    "Driers & Antiskinning Agents": (4, 12, KILO, [("Cobalt-free drier", "Kobaltfreier Trockenstoff"), ("Antiskinning agent", "Hautverhinderungsmittel")], DRUMS),
    "Extenders": (0.2, 2, KILO, [("Calcium carbonate, fine", "Calciumcarbonat, fein"), ("Talc", "Talkum"), ("Barium sulphate", "Bariumsulfat")], BAGS),
    "Light & Heat Stabilizers": (10, 40, KILO, [("UV absorber", "UV-Absorber")], DRUMS),
    "Rheology & Thixotropic Agents": (4, 15, KILO, [("Cellulose thickener", "Celluloseverdicker"), ("Bentonite thickener", "Bentonitverdicker")], BAGS),
    "Surfactants": (2, 8, KILO, [("Wetting agent", "Netzmittel"), ("Dispersing agent", "Dispergiermittel")], DRUMS),
    "Facility Management": (10, 45, PIECE, [("Door closer", "Türschließer"), ("LED tube", "LED-Röhre"), ("Air filter", "Luftfilter")], [("standard", "Standard")]),
    "Laboratory Supplies & Services": (3, 60, PIECE, [("Glass beaker", "Becherglas"), ("Sample bottle", "Probenflasche"), ("Measuring cylinder", "Messzylinder")],
                                       [("100 ml", "100 ml"), ("250 ml", "250 ml"), ("500 ml", "500 ml"), ("1,000 ml", "1.000 ml")]),
    "MRO (components)": (15, 120, PIECE, [("Ball bearing", "Kugellager"), ("Pump seal", "Pumpendichtung")], [("40 mm", "40 mm"), ("60 mm", "60 mm")]),
    "Pure Acrylics": (1, 3, KILO, [("Pure acrylic dispersion", "Reinacrylat-Dispersion")], DRUMS),
    "Commercial Printing": (0.5, 5, PIECE, [("Product leaflet", "Produktfaltblatt")], [("A4", "A4"), ("A5", "A5")]),
    "Point of Sales": (3, 40, PIECE, [("Shelf display", "Regaldisplay"), ("Colour card holder", "Farbkartenhalter"), ("Poster frame", "Plakatrahmen")],
                       [("small", "klein"), ("large", "groß")]),
    "Customers": (2, 30, PIECE, [("Sample tin", "Musterdose"), ("Colour fan", "Farbfächer"), ("Test panel", "Prüfplatte")], [("small", "klein"), ("large", "groß")]),
    "Packaging": (0.5, 5, PIECE, [("Folding carton", "Faltschachtel")], [("4 x 2.5 l", "4 x 2,5 l"), ("6 x 1 l", "6 x 1 l")]),
    "Labels": (4, 30, ("rolls", "Rollen"), [("Front label", "Frontetikett"), ("Back label", "Rückenetikett"), ("Hazard label", "Gefahrstoffetikett")], SIZES),
    "Metal Containers & Lids < 30L": (0.4, 3, PIECE, [("Metal tin", "Metalldose"), ("Metal lid for tin", "Metalldeckel für Dose")], SIZES),
    "Pallets": (6, 18, PIECE, [("Wooden pallet", "Holzpalette")], [("1200 x 800 mm", "1200 x 800 mm"), ("1200 x 1000 mm", "1200 x 1000 mm")]),
    "Plastic Containers & Lids < 30L": (0.4, 3, PIECE, [("Plastic bucket", "Kunststoffeimer"), ("Plastic lid for bucket", "Kunststoffdeckel für Eimer")], SIZES),
    "Plastic Film": (20, 60, ("rolls", "Rollen"), [("Stretch film", "Stretchfolie")], [("500 mm", "500 mm")]),
    "Corrosion Inhibitors": (4, 12, KILO, [("Zinc phosphate", "Zinkphosphat")], BAGS),
    "Effect Pigments": (15, 60, KILO, [("Pearl pigment", "Perlglanzpigment")], [("fine", "fein")]),
    "Business Gifts & Promotional Items": (2, 25, PIECE, [("Cap", "Kappe"), ("Mug", "Becher"), ("Ballpoint pen", "Kugelschreiber"), ("Tote bag", "Tragetasche")],
                                           [("white", "weiß"), ("blue", "blau"), ("red", "rot")]),
    "Products for Resale": (2, 45, PIECE, [("Paint brush", "Malerpinsel"), ("Paint roller", "Farbroller"), ("Masking tape", "Abklebeband"), ("Sanding sponge", "Schleifschwamm"),
                                           ("Filling knife", "Spachtel")],
                            [("25 mm", "25 mm"), ("38 mm", "38 mm"), ("50 mm", "50 mm"), ("100 mm", "100 mm")]),
    "Aliphatic Solvents": (0.8, 2.5, LITRE, [("White spirit", "Testbenzin")], [("200 l drum", "Fass 200 l"), ("tank truck", "Tankwagen")]),
    "Glycol & Ether Solvents": (1, 4, LITRE, [("Butyl glycol", "Butylglykol")], [("200 l drum", "Fass 200 l"), ("1,000 l IBC", "IBC 1.000 l")]),
    "Trading products (old structure)": (3, 40, PIECE, [("Wood stain", "Holzlasur"), ("Primer", "Grundierung"), ("Clear varnish", "Klarlack")], SIZES),
}

# 12 x 10 = 120 vendor names
NAME_STARTS = ["Aldor", "Brevin", "Corvel", "Dalmer", "Elvor", "Fenlo", "Gravin", "Holtar", "Jorven", "Kelmar", "Lundor", "Morvel"]
NAME_ENDS = ["beek", "dam", "gaard", "horst", "land", "mond", "rode", "stein", "veld", "wijk"]

# spend area -> last part of the vendor name in English and German
TRADES = {
    "Additives": ("Additives", "Additive"),
    "CAPEX & SOCS": ("Technical Supplies", "Technikbedarf"),
    "Latex & Monomers": ("Polymers", "Polymere"),
    "Marketing": ("Print & Display", "Druck & Display"),
    "Others": ("Supplies", "Bedarf"),
    "Packaging": ("Packaging", "Verpackungen"),
    "Pigments & Colorants": ("Pigments", "Pigmente"),
    "Sales": ("Trading", "Handel"),
    "Solvents": ("Solvents", "Lösemittel"),
    "Trading & End Products": ("Paint Supplies", "Malerbedarf"),
}

STREETS = ["Havenweg", "Industrieweg", "Molenstraat", "Kanaalkade", "Parallelweg", "Stationsweg", "Spoorlaan", "Energieweg"]
CITIES = ["Venlo", "Enschede", "Nijmegen", "Roermond", "Arnhem", "Emmen", "Tilburg", "Breda"]
BUYER = ["Nordlak Paints B.V.", "Accounts Payable", "Verfkade 12", "1000 AA Amsterdam"]
