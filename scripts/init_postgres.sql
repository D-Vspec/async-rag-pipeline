CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    name TEXT,
    model TEXT UNIQUE NOT NULL,
    description TEXT,
    brand TEXT,
    category TEXT,
    price NUMERIC(10,2) NOT NULL,
    score NUMERIC(6,4) NOT NULL
);

ALTER TABLE products ADD COLUMN IF NOT EXISTS name TEXT;
ALTER TABLE products ADD COLUMN IF NOT EXISTS description TEXT;
ALTER TABLE products ADD COLUMN IF NOT EXISTS brand TEXT;
ALTER TABLE products ADD COLUMN IF NOT EXISTS category TEXT;

INSERT INTO products (name, model, description, brand, category, price, score)
VALUES
    -- Laptops (1-8)
    ('ASUS ROG Zephyrus G14', 'Zephyr G14', 'Ultra-portable 14-inch gaming laptop featuring AMD Ryzen 9 processor and NVIDIA RTX 4060 graphics. Excellent for competitive gaming and content creation with a 165Hz QHD display and 16GB DDR5 RAM.', 'ASUS', 'laptops', 1099.99, 0.9820),
    ('Lenovo Legion Slim 5', 'Legion Slim 5', 'Thin and light 16-inch gaming laptop with advanced vapor-chamber cooling, Intel i7-13700H, RTX 4070, and a color-accurate 2560x1600 IPS panel. Ideal for gamers who travel frequently.', 'Lenovo', 'laptops', 1149.00, 0.9750),
    ('ASUS TUF A15', 'TUF A15', 'Rugged 15.6-inch gaming laptop built to MIL-STD-810H durability standards. Packs a Ryzen 7 7735HS and RTX 4050 at an affordable price point, great for students and first-time gamers.', 'ASUS', 'laptops', 999.00, 0.9510),
    ('Acer Nitro 16', 'Nitro 16', 'Budget-friendly 16-inch gaming laptop with Intel i5-13500H and RTX 4050 graphics. Features a 165Hz IPS display and upgradeable RAM slots, making it a solid entry-level gaming machine.', 'Acer', 'laptops', 949.00, 0.9340),
    ('Dell XPS 13 Plus', 'XPS 13 Plus', 'Premium ultrabook with a 13.4-inch OLED touchscreen, Intel Core Ultra 7, 32GB LPDDR5, and a seamless edge-to-edge keyboard. Weighs just 2.7 lbs — perfect for business professionals and developers.', 'Dell', 'laptops', 1399.99, 0.9710),
    ('Apple MacBook Air M3', 'MacBook Air M3', 'Fanless ultrabook powered by the Apple M3 chip with 8-core CPU and 10-core GPU. Features an all-day 18-hour battery, Liquid Retina display, and MagSafe charging. Ideal for students, writers, and creatives.', 'Apple', 'laptops', 1199.00, 0.9880),
    ('HP Spectre x360 14', 'Spectre x360 14', 'Convertible 2-in-1 laptop with a 14-inch 3K OLED touchscreen that folds 360 degrees. Intel Core Ultra 7, 16GB RAM, stylus support. Perfect for artists, note-takers, and professionals who want tablet versatility.', 'HP', 'laptops', 1349.00, 0.9630),
    ('Lenovo ThinkPad X1 Carbon Gen 11', 'ThinkPad X1 Carbon G11', 'Enterprise-grade ultrabook weighing 2.48 lbs with Intel vPro, a 14-inch 2.8K OLED display, fingerprint reader, and IR camera. Built for IT-managed corporate environments with top-tier keyboard comfort.', 'Lenovo', 'laptops', 1649.00, 0.9560),

    -- Smartphones (9-16)
    ('Samsung Galaxy S24 Ultra', 'Galaxy S24 Ultra', 'Flagship smartphone with a 6.8-inch Dynamic AMOLED 2X display, Snapdragon 8 Gen 3, 200MP camera system, built-in S Pen, and titanium frame. Excels at photography, multitasking, and AI-powered features.', 'Samsung', 'smartphones', 1299.99, 0.9790),
    ('Apple iPhone 15 Pro Max', 'iPhone 15 Pro Max', 'Premium smartphone with A17 Pro chip, 48MP triple-camera system with 5x optical zoom, titanium body, and USB-C. Outstanding for mobile videography, gaming, and the Apple ecosystem.', 'Apple', 'smartphones', 1199.00, 0.9850),
    ('Google Pixel 8 Pro', 'Pixel 8 Pro', 'AI-first smartphone featuring Google Tensor G3 chip, 50MP triple camera with Magic Eraser and Best Take, 6.7-inch LTPO OLED display. Best-in-class computational photography and 7 years of OS updates.', 'Google', 'smartphones', 999.00, 0.9720),
    ('OnePlus 12', 'OnePlus 12', 'Performance flagship with Snapdragon 8 Gen 3, 6.82-inch 2K LTPO AMOLED at 120Hz, Hasselblad-tuned 50MP camera, and 100W SUPERVOOC charging that goes from 0 to 100% in 26 minutes.', 'OnePlus', 'smartphones', 799.99, 0.9580),
    ('Samsung Galaxy A54 5G', 'Galaxy A54 5G', 'Mid-range smartphone with a 6.4-inch Super AMOLED display, IP67 water resistance, 50MP OIS camera, and 5000mAh battery. Offers flagship features at a budget price for everyday users.', 'Samsung', 'smartphones', 449.99, 0.9310),
    ('Apple iPhone SE 4', 'iPhone SE 4', 'Compact and affordable iPhone with A16 Bionic chip, 6.1-inch OLED display, Face ID, and 48MP camera. Delivers premium Apple performance in a smaller form factor for value-conscious buyers.', 'Apple', 'smartphones', 499.00, 0.9250),
    ('Xiaomi 14 Ultra', 'Xiaomi 14 Ultra', 'Photography-focused flagship co-engineered with Leica, featuring a 1-inch 50MP main sensor, variable aperture f/1.63-f/4.0, Snapdragon 8 Gen 3, and 90W HyperCharge. Outstanding for mobile photographers.', 'Xiaomi', 'smartphones', 899.00, 0.9490),
    ('Nothing Phone 2', 'Nothing Phone 2', 'Uniquely designed smartphone with transparent Glyph Interface LED lighting, Snapdragon 8+ Gen 1, 6.7-inch LTPO OLED, and stock-like NothingOS. Appeals to users who want distinctive design and clean software.', 'Nothing', 'smartphones', 599.00, 0.9150),

    -- Headphones & Audio (17-24)
    ('Sony WH-1000XM5', 'WH-1000XM5', 'Industry-leading wireless noise-cancelling headphones with 30-hour battery, multipoint Bluetooth, LDAC hi-res codec, and speak-to-chat. Ideal for frequent flyers, commuters, and open-office workers.', 'Sony', 'headphones', 349.99, 0.9870),
    ('Apple AirPods Pro 2', 'AirPods Pro 2 USB-C', 'True wireless earbuds with adaptive transparency, personalized spatial audio, conversational awareness, and USB-C MagSafe case. Seamless integration with iPhone, iPad, and Mac for hands-free convenience.', 'Apple', 'headphones', 249.00, 0.9810),
    ('Sennheiser Momentum 4', 'Momentum 4 Wireless', 'Audiophile-grade wireless headphones with 60-hour battery life, adaptive noise cancellation, and 42mm transducers tuned for natural, detailed sound. Sleek foldable design for music purists on the go.', 'Sennheiser', 'headphones', 299.95, 0.9650),
    ('Bose QuietComfort Ultra', 'QC Ultra Headphones', 'Premium noise-cancelling headphones with Bose Immersive Audio spatial sound, CustomTune ear mapping, and plush protein-leather cushions. Exceptional comfort for all-day wear and long-haul flights.', 'Bose', 'headphones', 429.00, 0.9740),
    ('JBL Charge 5', 'Charge 5', 'Portable Bluetooth speaker with IP67 waterproof and dustproof rating, 20-hour playtime, and a built-in power bank to charge your devices. Great for pool parties, camping, and beach trips.', 'JBL', 'speakers', 179.95, 0.9420),
    ('Sonos Era 300', 'Era 300', 'Spatial audio smart speaker with Dolby Atmos support, six drivers for room-filling 3D sound, Wi-Fi 6, Bluetooth, and AirPlay 2. Perfect for home theater surround setups and immersive music listening.', 'Sonos', 'speakers', 449.00, 0.9530),
    ('Audio-Technica ATH-M50x', 'ATH-M50x', 'Professional studio monitor headphones with 45mm large-aperture drivers, exceptional clarity across the frequency range, and swiveling earcups. Industry standard for mixing, mastering, and critical listening.', 'Audio-Technica', 'headphones', 149.00, 0.9380),
    ('Shure SM7B', 'SM7B', 'Professional dynamic cardioid microphone favored by podcasters, streamers, and vocalists. Features electromagnetic shielding, bass rolloff and presence boost switches, and a smooth flat frequency response.', 'Shure', 'microphones', 399.00, 0.9760),

    -- Cameras & Photography (25-32)
    ('Sony Alpha a7 IV', 'A7 IV', 'Full-frame mirrorless camera with 33MP Exmor R sensor, 759-point phase-detect autofocus, 4K 60p video, and 10fps burst shooting. Versatile hybrid camera for professional photographers and videographers.', 'Sony', 'cameras', 2498.00, 0.9830),
    ('Canon EOS R6 Mark II', 'EOS R6 II', 'Hybrid mirrorless camera with 24.2MP full-frame sensor, up to 40fps electronic shutter, 6K RAW video, and Dual Pixel CMOS AF II. Excellent for wildlife, sports, and event photography.', 'Canon', 'cameras', 2299.00, 0.9770),
    ('Fujifilm X-T5', 'X-T5', 'Retro-styled APS-C mirrorless camera with 40.2MP X-Trans CMOS 5 HR sensor, in-body stabilization, classic film simulation modes, and analog dials. Beloved by street photographers and enthusiasts.', 'Fujifilm', 'cameras', 1699.00, 0.9690),
    ('DJI Air 3', 'Air 3', 'Compact foldable drone with dual cameras (wide and 3x telephoto), 46-minute flight time, omnidirectional obstacle sensing, and 4K HDR video. Ideal for travel vloggers and aerial landscape photography.', 'DJI', 'drones', 1099.00, 0.9550),
    ('GoPro HERO12 Black', 'HERO12 Black', 'Rugged waterproof action camera with 5.3K 60fps video, HyperSmooth 6.0 stabilization, HDR photo mode, and Bluetooth audio support. Built for extreme sports, diving, and adventure content creation.', 'GoPro', 'cameras', 399.99, 0.9470),
    ('DJI Osmo Pocket 3', 'Osmo Pocket 3', 'Handheld gimbal camera with a 1-inch CMOS sensor, 4K 120fps slow-motion, 2-inch rotatable AMOLED touchscreen, and 3-axis mechanical stabilization. Perfect for vlogging, interviews, and on-the-go filmmaking.', 'DJI', 'cameras', 519.00, 0.9410),
    ('Nikon Z8', 'Z8', 'Professional full-frame mirrorless camera with 45.7MP stacked CMOS sensor, 8K RAW internal recording, 120fps at 4K, and advanced 3D tracking AF. Designed for demanding commercial and editorial work.', 'Nikon', 'cameras', 3996.95, 0.9850),
    ('Insta360 X4', 'X4', '360-degree action camera shooting 8K 360 video and 72MP photos with FlowState stabilization and AI-powered reframing. Lets you capture everything and choose your angle in post-production.', 'Insta360', 'cameras', 499.99, 0.9280),

    -- Televisions & Displays (33-38)
    ('LG C3 65" OLED', 'LG C3 65', 'Self-lit 4K OLED TV with infinite contrast ratio, Dolby Vision and Atmos, 120Hz refresh rate with VRR, and webOS smart platform. Outstanding for home cinema, HDR gaming, and dark-room viewing.', 'LG', 'televisions', 1499.99, 0.9810),
    ('Samsung S95C 55" QD-OLED', 'S95C 55', 'Quantum Dot OLED TV combining deep blacks with ultra-vibrant colors, Tizen smart hub, 144Hz gaming mode, and Neural Quantum Processor. Exceptional for HDR content and bright-room performance.', 'Samsung', 'televisions', 1799.99, 0.9780),
    ('Sony Bravia XR A95L 65"', 'A95L 65', 'Premium QD-OLED TV with Sony Cognitive Processor XR, Acoustic Surface Audio+ that turns the screen into a speaker, and Netflix Adaptive Calibrated Mode. Reference-grade picture for cinephiles.', 'Sony', 'televisions', 2799.99, 0.9860),
    ('Dell UltraSharp U2723QE', 'U2723QE', '27-inch 4K USB-C hub monitor with IPS Black panel, 98% DCI-P3 color, 90W Power Delivery, and built-in KVM switch. Designed for designers, developers, and multi-device professionals.', 'Dell', 'monitors', 519.99, 0.9590),
    ('ASUS ProArt PA32UCG-K', 'PA32UCG-K', '32-inch 4K HDR mini-LED monitor with 1600-nit peak brightness, hardware calibration, Thunderbolt 4, and Delta E < 1 color accuracy. Professional reference display for color grading and photo editing.', 'ASUS', 'monitors', 3499.00, 0.9750),
    ('Samsung Odyssey OLED G8 34"', 'Odyssey G8 34', '34-inch ultrawide QD-OLED curved gaming monitor with 175Hz refresh rate, 0.03ms response time, AMD FreeSync Premium, and Smart TV apps built in. Immersive for sim racing and ultrawide gaming.', 'Samsung', 'monitors', 1299.99, 0.9670),

    -- Kitchen Appliances (39-46)
    ('Breville Barista Express Impress', 'Barista Express Impress', 'Semi-automatic espresso machine with built-in conical burr grinder, assisted tamping system, digital temperature control, and a steam wand for microfoam milk. Perfect for home baristas learning to pull cafe-quality shots.', 'Breville', 'kitchen appliances', 749.95, 0.9720),
    ('KitchenAid Artisan 5-Quart Stand Mixer', 'Artisan KSM150', 'Iconic tilt-head stand mixer with 10 speeds, 5-quart stainless steel bowl, and a planetary mixing action that reaches every corner. Includes flat beater, dough hook, and wire whip for baking, kneading, and whipping.', 'KitchenAid', 'kitchen appliances', 449.99, 0.9680),
    ('Vitamix A3500 Ascent', 'A3500 Ascent', 'High-performance blender with variable speed dial, touchscreen controls, self-detect technology, and a 2.2HP motor that crushes ice, blends hot soups, and makes nut butter. Built to last with a 10-year warranty.', 'Vitamix', 'kitchen appliances', 649.95, 0.9610),
    ('Instant Pot Duo Plus 6-Quart', 'Duo Plus 6Qt', '9-in-1 programmable pressure cooker that also functions as a slow cooker, rice cooker, steamer, sauté pan, yogurt maker, sterilizer, and warmer. Cooks meals up to 70% faster than traditional methods for busy families.', 'Instant Pot', 'kitchen appliances', 119.99, 0.9540),
    ('Dyson Pure Hot+Cool HP07', 'HP07', 'Air purifier, heater, and bladeless fan in one unit with HEPA H13 and activated carbon filtration. Captures 99.97% of particles, removes VOCs and odors, and projects purified air across the room year-round.', 'Dyson', 'home appliances', 569.99, 0.9490),
    ('Nespresso Vertuo Next', 'Vertuo Next', 'Single-serve coffee and espresso machine using centrifusion barcode-reading technology to brew five cup sizes. One-touch operation, 30-second heat-up, and compatible with Nespresso Vertuo capsules.', 'Nespresso', 'kitchen appliances', 159.00, 0.9220),
    ('Lodge 10.25-inch Cast Iron Skillet', 'Lodge L8SK3', 'Pre-seasoned cast iron skillet with superior heat retention and even cooking. Oven-safe to any temperature, works on all cooktops including induction, and develops a natural non-stick patina over time. A kitchen essential for searing, frying, and baking.', 'Lodge', 'cookware', 34.99, 0.9450),
    ('Ninja Foodi 10-in-1 XL Pro Air Oven', 'Foodi XL Pro DT201', 'Countertop convection oven with air fry, dehydrate, bake, roast, broil, toast, and pizza functions. Fits a 5-lb chicken or two 12-inch pizzas with True Surround Convection up to 450°F for faster, crispier results.', 'Ninja', 'kitchen appliances', 299.99, 0.9360),

    -- Fitness & Wearables (47-54)
    ('Apple Watch Ultra 2', 'Watch Ultra 2', 'Rugged titanium smartwatch with 49mm case, precision dual-frequency GPS, 36-hour battery (72 in low-power mode), depth gauge, siren, and night mode. Built for trail runners, divers, and endurance athletes.', 'Apple', 'wearables', 799.00, 0.9830),
    ('Garmin Fenix 7X Solar', 'Fenix 7X Solar', 'Multisport GPS watch with solar charging lens, topo maps, multi-band GNSS, pulse oximetry, training load analysis, and up to 37 days battery. Engineered for ultrarunners, hikers, and outdoor adventurers.', 'Garmin', 'wearables', 899.99, 0.9790),
    ('Whoop 4.0', 'Whoop 4.0', 'Screen-free wearable fitness tracker that monitors strain, recovery, sleep quality, and HRV 24/7. Provides daily readiness scores and coaching insights via the app. Worn by professional athletes for data-driven training optimization.', 'Whoop', 'wearables', 239.00, 0.9350),
    ('Oura Ring Gen 3', 'Oura Ring Gen 3', 'Titanium smart ring that tracks sleep stages, heart rate, body temperature trends, and activity without a screen. Weighs 4-6 grams, lasts 7 days on a charge, and offers personalized readiness scores for wellness-focused individuals.', 'Oura', 'wearables', 299.00, 0.9440),
    ('Peloton Bike+', 'Bike+', 'Premium indoor cycling bike with a 24-inch rotating HD touchscreen, Apple GymKit integration, auto-follow resistance, and thousands of live and on-demand classes. Brings the boutique studio experience home.', 'Peloton', 'fitness equipment', 2495.00, 0.9510),
    ('Theragun PRO Plus', 'PRO Plus', 'Professional-grade percussive therapy massage gun with a brushless motor, adjustable arm, OLED screen, Bluetooth app control, and 6 interchangeable heads. Delivers deep-tissue relief for athletes and physical therapy recovery.', 'Therabody', 'fitness equipment', 499.00, 0.9380),
    ('Fitbit Charge 6', 'Charge 6', 'Slim fitness tracker with built-in GPS, Google Maps, continuous heart rate monitoring, stress management score, SpO2, and 7-day battery life. Budget-friendly daily health companion compatible with Android and iPhone.', 'Fitbit', 'wearables', 159.95, 0.9270),
    ('Hyperice Normatec 3 Legs', 'Normatec 3 Legs', 'Dynamic air compression recovery boots with 7 levels of pressure, Bluetooth app control, and ZoneBoost targeted therapy. Used by NBA and NFL teams for post-workout muscle recovery and reducing soreness.', 'Hyperice', 'fitness equipment', 799.00, 0.9460),

    -- Gaming (55-62)
    ('Sony PlayStation 5 Slim', 'PS5 Slim', 'Compact next-gen gaming console with custom AMD Zen 2 CPU, RDNA 2 GPU, 1TB SSD with 5.5GB/s read speeds, 4K 120Hz gaming, ray tracing, and haptic DualSense controller. Plays thousands of PS5 and PS4 titles.', 'Sony', 'gaming consoles', 449.99, 0.9820),
    ('Nintendo Switch OLED', 'Switch OLED', 'Hybrid handheld-and-docked gaming console with a vivid 7-inch OLED screen, wide adjustable stand, 64GB storage, and enhanced audio. Play Mario, Zelda, and Pokémon at home or on the go.', 'Nintendo', 'gaming consoles', 349.99, 0.9640),
    ('Xbox Elite Wireless Controller Series 2', 'Elite Controller S2', 'Premium gaming controller with adjustable-tension thumbsticks, shorter hair-trigger locks, wrap-around rubberized grip, and up to 40 hours of battery. Fully customizable via Xbox Accessories app for competitive gamers.', 'Microsoft', 'gaming accessories', 179.99, 0.9530),
    ('SteelSeries Arctis Nova Pro Wireless', 'Arctis Nova Pro Wireless', 'High-fidelity wireless gaming headset with hot-swappable dual batteries, active noise cancellation, retractable ClearCast Gen 2 mic, and simultaneous 2.4GHz plus Bluetooth connectivity. For PC and console gamers who demand audiophile quality.', 'SteelSeries', 'gaming accessories', 349.99, 0.9680),
    ('Razer DeathAdder V3 Pro', 'DeathAdder V3 Pro', 'Ultra-lightweight 63g wireless gaming mouse with Focus Pro 30K optical sensor, 90-hour battery, gen-3 optical switches, and an ergonomic shape refined over 15 years. Top choice for FPS esports competitors.', 'Razer', 'gaming accessories', 149.99, 0.9570),
    ('Secretlab Titan Evo 2022', 'Titan Evo 2022', 'Ergonomic gaming chair with 4-way lumbar support, cold-cure foam, magnetic memory foam head pillow, and multi-tilt mechanism. Available in fabric, leather, or NAPA leather — designed for marathon gaming and work sessions.', 'Secretlab', 'furniture', 519.00, 0.9500),
    ('ASUS ROG Swift PG27AQN', 'PG27AQN', '27-inch 1440p IPS gaming monitor with a blazing 360Hz refresh rate, NVIDIA G-Sync, 1ms GTG response time, and HDR600. The fastest QHD monitor available, built for competitive esports players.', 'ASUS', 'monitors', 999.99, 0.9620),
    ('Elgato Stream Deck MK.2', 'Stream Deck MK.2', 'Customizable 15-key LCD macro pad for streamers and content creators. Assign OBS scene switches, audio controls, smart home triggers, and app shortcuts to each key with custom icons. Streamlines any live-streaming workflow.', 'Elgato', 'gaming accessories', 149.99, 0.9410),

    -- Home & Furniture (63-68)
    ('Herman Miller Aeron Chair', 'Aeron Remastered', 'Iconic ergonomic office chair with 8Z Pellicle mesh, PostureFit SL spinal support, adjustable arms, and three size options. Engineered for 12+ hours of seated work with a 12-year warranty. The gold standard in office seating.', 'Herman Miller', 'furniture', 1395.00, 0.9840),
    ('Dyson V15 Detect', 'V15 Detect', 'Cordless stick vacuum with a green laser that reveals microscopic dust on hard floors, piezo sensor that counts and sizes particles, and HEPA filtration. Up to 60 minutes runtime with an LCD screen showing real-time suction data.', 'Dyson', 'home appliances', 749.99, 0.9700),
    ('iRobot Roomba j7+', 'Roomba j7+', 'Self-emptying robot vacuum with PrecisionVision navigation that identifies and avoids obstacles like cords and pet waste. Smart mapping for room-specific cleaning schedules, ideal for pet owners and multi-room homes.', 'iRobot', 'home appliances', 599.99, 0.9550),
    ('Philips Hue Starter Kit (4 bulbs + bridge)', 'Hue Starter Kit E26', 'Smart LED lighting starter set with four color-changing A19 bulbs and Hue Bridge hub. 16 million colors, voice control via Alexa and Google, automated routines, and geofencing — transforms any room atmosphere instantly.', 'Philips', 'smart home', 179.99, 0.9430),
    ('ecobee SmartThermostat Premium', 'SmartThermostat Premium', 'Smart thermostat with built-in air quality monitor, Siri and Alexa voice assistant, room-specific temperature sensors, and energy usage reports. Saves up to 26% on heating and cooling bills with smart scheduling.', 'ecobee', 'smart home', 249.99, 0.9380),
    ('Casper Original Mattress (Queen)', 'Casper Original Queen', 'Foam mattress with three layers: AirScape perforated top for breathability, zoned support memory foam for spinal alignment, and durable base foam. Medium-firm feel delivered in a box with a 100-night trial and 10-year warranty.', 'Casper', 'furniture', 1095.00, 0.9310),

    -- Tools & Outdoor (69-76)
    ('DeWalt 20V MAX Drill/Driver Kit', 'DCD771C2', 'Compact cordless drill/driver with a 1/2-inch single-sleeve ratcheting chuck, two-speed transmission (0-450 / 0-1500 RPM), and two 1.3Ah lithium-ion batteries. Lightweight and reliable for home repairs and DIY woodworking projects.', 'DeWalt', 'power tools', 99.00, 0.9520),
    ('Milwaukee M18 FUEL Circular Saw', 'M18 FUEL 2732-20', '7-1/4 inch brushless cordless circular saw with 5800 RPM, electronic brake, and LED cut-line indicator. Delivers corded-level cutting power for framing, plywood, and dimensional lumber on construction job sites.', 'Milwaukee', 'power tools', 279.00, 0.9480),
    ('Yeti Tundra 45 Cooler', 'Tundra 45', 'Rotomolded hard cooler with 2+ inches of PermFrost insulation, a freezer-quality gasket, and bear-resistant certification. Holds 26 cans with ice for days. Essential for camping, tailgating, and fishing expeditions.', 'Yeti', 'outdoor gear', 325.00, 0.9560),
    ('REI Co-op Half Dome SL 2+ Tent', 'Half Dome SL 2+', 'Lightweight 2-person backpacking tent weighing 4 lbs 4 oz with color-coded pole setup, two doors, two vestibules, and DAC Featherlite poles. Excellent ventilation and rain protection for three-season backcountry trips.', 'REI', 'outdoor gear', 329.00, 0.9410),
    ('Osprey Atmos AG 65 Backpack', 'Atmos AG 65', '65-liter backpacking pack with Anti-Gravity suspension mesh back panel, adjustable torso length, Stow-on-the-Go trekking pole attachment, and integrated rain cover. Distributes heavy loads comfortably for multi-day hikes.', 'Osprey', 'outdoor gear', 300.00, 0.9630),
    ('Weber Spirit II E-310', 'Spirit II E-310', 'Three-burner propane gas grill with 529 sq-in cooking area, porcelain-enameled cast-iron grates, GS4 grilling system, and built-in lid thermometer. Reliable everyday backyard grill for steaks, burgers, and vegetables.', 'Weber', 'outdoor gear', 489.00, 0.9370),
    ('Leatherman Wave+', 'Wave+', '18-in-1 stainless steel multi-tool with pliers, wire cutters, knife blades, saw, scissors, screwdrivers, and a bit driver. Locks all blades for safety and fits in a belt sheath. The ultimate pocket tool for camping, repairs, and everyday carry.', 'Leatherman', 'tools', 109.95, 0.9590),
    ('Black Diamond Spot 400 Headlamp', 'Spot 400', 'Rechargeable waterproof headlamp with 400-lumen output, red night-vision mode, proximity and distance beam settings, and a memory brightness feature. Compact and essential for trail running, caving, and nighttime camping.', 'Black Diamond', 'outdoor gear', 49.99, 0.9250),

    -- Office & Productivity (77-82)
    ('Logitech MX Master 3S', 'MX Master 3S', 'Ergonomic wireless mouse with MagSpeed electromagnetic scroll wheel (1000 lines/second), 8K DPI sensor that tracks on glass, quiet clicks, and flow cross-computer control. The productivity mouse of choice for developers and designers.', 'Logitech', 'peripherals', 99.99, 0.9750),
    ('Keychron Q1 Pro', 'Q1 Pro', '75% layout wireless mechanical keyboard with hot-swappable Gateron Jupiter switches, QMK/VIA firmware customization, gasket mount, south-facing RGB, and a CNC aluminum case. Premium typing experience for programmers and enthusiasts.', 'Keychron', 'peripherals', 199.00, 0.9580),
    ('CalDigit TS4 Thunderbolt 4 Dock', 'TS4', '18-port Thunderbolt 4 docking station with 98W laptop charging, three Thunderbolt 4 downstream ports, 2.5GbE Ethernet, SD/microSD slots, and support for dual 6K displays. One-cable desktop setup for MacBook and PC users.', 'CalDigit', 'peripherals', 379.99, 0.9540),
    ('Autonomous ErgoChair Plus', 'ErgoChair Plus', 'Adaptive ergonomic office chair with frameless construction, TPE mesh backrest, responsive lumbar zone, and 11 adjustable points. Supports natural movement and posture correction for developers and remote workers.', 'Autonomous', 'furniture', 499.00, 0.9420),
    ('reMarkable 2', 'reMarkable 2', 'E-ink tablet that feels like writing on paper, with a 10.3-inch CANVAS display, zero glare, and near-zero latency stylus. Converts handwritten notes to text, syncs to cloud, and has weeks of battery. For thinkers who prefer pen to keyboard.', 'reMarkable', 'tablets', 449.00, 0.9460),
    ('Jabra Speak2 75', 'Speak2 75', 'Portable USB-C and Bluetooth speakerphone with a full-range 65mm speaker, four-mic beamforming array, and music mode. Microsoft Teams and Zoom certified — designed for hybrid workers taking conference calls from any room.', 'Jabra', 'peripherals', 329.99, 0.9310),

    -- Musical Instruments (83-88)
    ('Fender Player Stratocaster', 'Player Strat MN', 'Classic electric guitar with an alder body, maple neck, three Player Series Alnico 5 single-coil pickups, 2-point tremolo bridge, and 22 medium jumbo frets. Versatile tone from blues to rock — the world''s most popular guitar shape.', 'Fender', 'musical instruments', 849.99, 0.9710),
    ('Yamaha P-125a Digital Piano', 'P-125a', '88-key weighted digital piano with GHS (Graded Hammer Standard) action, 24 instrument voices, built-in stereo speakers, and USB connectivity. Compact design for apartments and practice rooms — ideal for students and intermediate pianists.', 'Yamaha', 'musical instruments', 649.99, 0.9530),
    ('Roland TD-17KVX V-Drums', 'TD-17KVX', 'Electronic drum kit with mesh-head snare and toms, a 12-inch ride cymbal with bell trigger, TD-17 module with 50 preset kits, Bluetooth audio, and coach mode. Quiet enough for apartments yet expressive enough for live performance.', 'Roland', 'musical instruments', 1699.00, 0.9560),
    ('Focusrite Scarlett 2i2 4th Gen', 'Scarlett 2i2 4G', 'USB-C audio interface with two high-quality preamps, Air mode for open and bright vocal recording, 192kHz/24-bit conversion, and ultra-low latency. The go-to interface for home studio recording, podcasting, and beat production.', 'Focusrite', 'musical instruments', 169.99, 0.9640),
    ('Boss Katana-50 MkII', 'Katana-50 MkII', '50-watt guitar combo amplifier with a custom 12-inch speaker, five amp voicings (Clean, Crunch, Lead, Brown, Acoustic), built-in Boss effects, and a power control for bedroom-to-stage volume. Exceptional versatility at an unbeatable price.', 'Boss', 'musical instruments', 259.99, 0.9470),
    ('Akai MPK Mini MK3', 'MPK Mini MK3', 'Compact 25-key USB MIDI controller with velocity-sensitive keys, 8 backlit MPC-style pads, 8 assignable knobs, and a built-in arpeggiator. Includes MPC Beats software — portable music production for beatmakers and producers.', 'Akai', 'musical instruments', 119.00, 0.9350),

    -- Health & Personal Care (89-94)
    ('Philips Sonicare DiamondClean 9000', 'DiamondClean 9000', 'Premium sonic electric toothbrush with 62,000 brush strokes per minute, four intensity settings, BrushSync sensor for head replacement reminders, and a sleek USB charging travel case. Removes up to 20x more plaque than manual brushing.', 'Philips', 'personal care', 229.99, 0.9530),
    ('Dyson Airwrap Multi-Styler', 'Airwrap Complete Long', 'Hair styling tool using the Coanda effect to curl, wave, smooth, and dry without extreme heat. Includes six attachments for different hair types and lengths. Reduces heat damage while delivering salon-quality results at home.', 'Dyson', 'personal care', 599.99, 0.9680),
    ('Withings Body+ Smart Scale', 'Body+', 'Wi-Fi smart scale that measures weight, body fat percentage, water percentage, muscle mass, and bone mass. Syncs with Apple Health, Google Fit, and Fitbit. Multi-user auto-recognition and pregnancy tracker mode for comprehensive health monitoring.', 'Withings', 'health devices', 99.95, 0.9290),
    ('Theragun Mini 2.0', 'Mini 2.0', 'Ultra-portable percussion massage device that fits in your palm with a brushless motor, three speed settings, and QuietForce Technology. Weighs 1.35 lbs and treats muscle tension, knots, and soreness anywhere — gym bag essential.', 'Therabody', 'health devices', 199.00, 0.9310),
    ('Levoit Core 300S Air Purifier', 'Core 300S', 'Smart air purifier with H13 True HEPA 3-stage filtration for rooms up to 1095 sq ft. VeSync app and voice control, auto mode adjusts fan speed by air quality, and sleep mode at 24dB. Removes 99.97% of allergens, pollen, dust, and pet dander.', 'Levoit', 'home appliances', 149.99, 0.9420),
    ('Oral-B iO Series 9', 'iO Series 9', 'Smart electric toothbrush with AI-powered 3D tracking that maps your mouth to ensure 100% coverage. Magnetic iO drive, 7 cleaning modes, interactive color display, and a premium travel case. Recommended by dentists for superior plaque removal.', 'Oral-B', 'personal care', 299.99, 0.9480),

    -- Books & Education (95-97)
    ('Kindle Paperwhite Signature Edition', 'Paperwhite SE 2024', 'Waterproof e-reader with a 6.8-inch 300ppi glare-free display, adjustable warm light, 32GB storage, wireless charging, and auto-adjusting front light. Holds thousands of books with weeks of battery — perfect for avid readers.', 'Amazon', 'e-readers', 189.99, 0.9570),
    ('Apple iPad Air M2', 'iPad Air M2', '11-inch tablet with M2 chip, Liquid Retina display, Apple Pencil Pro support, Stage Manager multitasking, and USB-C. Powerful enough for illustration, note-taking, video editing, and light software development in a portable form factor.', 'Apple', 'tablets', 599.00, 0.9720),
    ('Rocketbook Fusion Smart Notebook', 'Fusion A5', 'Reusable notebook with 42 pages of dot-grid, lined, calendar, and list templates. Write with Pilot FriXion pens, scan pages with the app to cloud storage, then wipe clean with a damp cloth. Eco-friendly and endlessly reusable for students and meeting notes.', 'Rocketbook', 'stationery', 37.99, 0.9180),

    -- Networking & Smart Home (98-100)
    ('Ubiquiti UniFi Dream Machine Pro', 'UDM-Pro', 'All-in-one network appliance with a security gateway, UniFi Network controller, 10G SFP+ WAN, 8-port managed switch, and Protect NVR with 3.5-inch HDD bay. Enterprise-grade networking for prosumers and small businesses.', 'Ubiquiti', 'networking', 379.00, 0.9660),
    ('TP-Link Deco XE75 (3-pack)', 'Deco XE75 3pk', 'Tri-band Wi-Fi 6E mesh system covering up to 7200 sq ft with speeds up to 5400Mbps. Supports 200+ devices, WPA3 encryption, built-in antivirus, and seamless roaming. Eliminates dead zones in large homes and multi-story buildings.', 'TP-Link', 'networking', 299.99, 0.9510),
    ('Aqara Smart Lock U200', 'U200', 'Matter-compatible smart deadbolt with fingerprint recognition, NFC unlock, Apple Home Key, passcode, and physical key backup. Auto-lock, voice control via Siri/Alexa/Google, and activity logs. Secure keyless entry for smart home enthusiasts.', 'Aqara', 'smart home', 229.99, 0.9370)
ON CONFLICT (model)
DO UPDATE SET
    name = EXCLUDED.name,
    description = EXCLUDED.description,
    brand = EXCLUDED.brand,
    category = EXCLUDED.category,
    price = EXCLUDED.price,
    score = EXCLUDED.score;

CREATE TABLE IF NOT EXISTS query_registry (
    query_uuid UUID PRIMARY KEY,
    sql_query TEXT NOT NULL,
    request_id TEXT,
    trace_id TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
