"""Curated starter food database.

Values are per 100 g (or 100 ml for liquids) and are approximations drawn from
USDA FoodData Central and the Indian Food Composition Tables (IFCT 2017). They are
good enough for diet tracking, not for clinical use. Extend with the open
Indian Nutrient Databank (INDB) or USDA FDC imports — see README.

diet: vegan | vegetarian (dairy/honey) | egg | fish | meat
units: household unit -> grams
"""

# (slug, name, category, kcal, protein, carbs, fat, fiber, diet, allergens, units)
_RAW: list[tuple] = [
    # Grains & staples
    ("oats", "Rolled oats (dry)", "grains", 389, 16.9, 66.3, 6.9, 10.6, "vegan", [], {"cup": 80, "tbsp": 5}),
    ("rice_white_cooked", "White rice (cooked)", "grains", 130, 2.7, 28.2, 0.3, 0.4, "vegan", [], {"katori": 150, "cup": 158}),
    ("rice_white_raw", "White rice (raw)", "grains", 365, 7.1, 80.0, 0.7, 1.3, "vegan", [], {"cup": 185}),
    ("rice_brown_cooked", "Brown rice (cooked)", "grains", 123, 2.7, 25.6, 1.0, 1.6, "vegan", [], {"katori": 150, "cup": 195}),
    ("roti", "Roti / chapati (whole wheat, no ghee)", "grains", 300, 9.6, 52.0, 6.0, 6.0, "vegan", ["gluten"], {"piece": 40}),
    ("atta", "Whole wheat flour (atta)", "grains", 340, 13.2, 72.0, 2.5, 10.7, "vegan", ["gluten"], {"cup": 120, "tbsp": 8}),
    ("bread_white", "White bread", "grains", 265, 9.0, 49.0, 3.2, 2.7, "vegan", ["gluten"], {"slice": 25}),
    ("bread_whole_wheat", "Whole wheat bread", "grains", 252, 12.5, 43.0, 3.5, 6.0, "vegan", ["gluten"], {"slice": 28}),
    ("poha_dry", "Poha / flattened rice (dry)", "grains", 346, 6.6, 77.0, 1.2, 2.0, "vegan", [], {"cup": 60}),
    ("idli", "Idli", "grains", 130, 4.5, 27.0, 0.5, 1.5, "vegan", [], {"piece": 40}),
    ("dosa_plain", "Plain dosa", "grains", 170, 4.0, 27.0, 5.0, 1.0, "vegan", [], {"piece": 70}),
    ("quinoa_cooked", "Quinoa (cooked)", "grains", 120, 4.4, 21.3, 1.9, 2.8, "vegan", [], {"cup": 185}),
    ("pasta_cooked", "Pasta (cooked)", "grains", 158, 5.8, 30.9, 0.9, 1.8, "vegan", ["gluten"], {"cup": 140}),
    ("cornflakes", "Cornflakes", "grains", 357, 7.5, 84.0, 0.4, 3.3, "vegan", [], {"cup": 28}),
    ("potato_boiled", "Potato (boiled)", "vegetables", 87, 1.9, 20.0, 0.1, 1.8, "vegan", [], {"medium": 150}),
    ("sweet_potato_boiled", "Sweet potato (boiled)", "vegetables", 76, 1.4, 17.7, 0.1, 2.5, "vegan", [], {"medium": 130}),
    # Pulses & legumes
    ("dal_cooked", "Dal (cooked lentils, plain)", "pulses", 116, 9.0, 20.0, 0.4, 7.9, "vegan", [], {"katori": 150, "cup": 200}),
    ("moong_dal_raw", "Moong dal (raw)", "pulses", 348, 24.5, 59.0, 1.2, 8.0, "vegan", [], {"cup": 200, "tbsp": 12}),
    ("masoor_dal_raw", "Masoor dal (raw)", "pulses", 352, 24.6, 63.0, 1.1, 10.7, "vegan", [], {"cup": 190, "tbsp": 12}),
    ("chickpeas_cooked", "Chickpeas / chole (cooked)", "pulses", 164, 8.9, 27.4, 2.6, 7.6, "vegan", [], {"katori": 150, "cup": 164}),
    ("rajma_cooked", "Rajma / kidney beans (cooked)", "pulses", 127, 8.7, 22.8, 0.5, 6.4, "vegan", [], {"katori": 150, "cup": 177}),
    ("moong_sprouts", "Moong sprouts", "pulses", 30, 3.0, 5.9, 0.2, 1.8, "vegan", [], {"cup": 104, "katori": 100}),
    ("soya_chunks", "Soya chunks (dry)", "pulses", 345, 52.0, 33.0, 0.5, 13.0, "vegan", ["soy"], {"cup": 50}),
    ("tofu_firm", "Tofu (firm)", "protein", 144, 17.3, 2.8, 8.7, 2.3, "vegan", ["soy"], {"cup": 250}),
    # Dairy
    ("paneer", "Paneer", "dairy", 265, 18.3, 1.2, 20.8, 0.0, "vegetarian", ["milk"], {"cube": 15, "cup": 120}),
    ("milk_toned", "Toned milk (3% fat)", "dairy", 58, 3.1, 4.7, 3.0, 0.0, "vegetarian", ["milk"], {"ml": 1, "glass": 250, "cup": 240}),
    ("milk_whole", "Whole milk", "dairy", 61, 3.2, 4.8, 3.3, 0.0, "vegetarian", ["milk"], {"ml": 1, "glass": 250, "cup": 240}),
    ("milk_skim", "Skimmed milk", "dairy", 34, 3.4, 5.0, 0.1, 0.0, "vegetarian", ["milk"], {"ml": 1, "glass": 250, "cup": 240}),
    ("curd", "Curd / dahi (whole milk)", "dairy", 61, 3.5, 4.7, 3.3, 0.0, "vegetarian", ["milk"], {"katori": 150, "cup": 245}),
    ("greek_yogurt", "Greek yogurt (non-fat)", "dairy", 59, 10.2, 3.6, 0.4, 0.0, "vegetarian", ["milk"], {"cup": 225}),
    ("cheddar", "Cheddar cheese", "dairy", 403, 22.9, 3.1, 33.1, 0.0, "vegetarian", ["milk"], {"slice": 20}),
    ("butter", "Butter", "fats", 717, 0.9, 0.1, 81.0, 0.0, "vegetarian", ["milk"], {"tbsp": 14, "tsp": 5}),
    ("ghee", "Ghee", "fats", 876, 0.3, 0.0, 99.5, 0.0, "vegetarian", ["milk"], {"tbsp": 13, "tsp": 5}),
    ("whey_protein", "Whey protein powder", "protein", 400, 80.0, 8.0, 6.0, 0.0, "vegetarian", ["milk"], {"scoop": 30}),
    # Eggs, meat & fish
    ("egg_whole", "Egg (whole)", "protein", 143, 12.6, 0.7, 9.5, 0.0, "egg", ["egg"], {"piece": 50}),
    ("egg_white", "Egg white", "protein", 52, 10.9, 0.7, 0.2, 0.0, "egg", ["egg"], {"piece": 33}),
    ("chicken_breast_cooked", "Chicken breast (cooked, skinless)", "protein", 165, 31.0, 0.0, 3.6, 0.0, "meat", [], {"piece": 120}),
    ("chicken_breast_raw", "Chicken breast (raw, skinless)", "protein", 120, 22.5, 0.0, 2.6, 0.0, "meat", [], {"piece": 170}),
    ("chicken_thigh_cooked", "Chicken thigh (cooked, skinless)", "protein", 179, 24.8, 0.0, 8.2, 0.0, "meat", [], {"piece": 70}),
    ("mutton_cooked", "Mutton / goat (cooked)", "protein", 143, 27.1, 0.0, 3.0, 0.0, "meat", [], {"katori": 120}),
    ("fish_tilapia_cooked", "White fish, tilapia (cooked)", "protein", 128, 26.2, 0.0, 2.7, 0.0, "fish", ["fish"], {"fillet": 90}),
    ("tuna_canned", "Tuna (canned in water)", "protein", 116, 25.5, 0.0, 0.8, 0.0, "fish", ["fish"], {"can": 140}),
    ("prawns_cooked", "Prawns (cooked)", "protein", 99, 24.0, 0.2, 0.3, 0.0, "fish", ["shellfish"], {"cup": 145}),
    # Nuts, seeds & fats
    ("peanuts", "Peanuts", "nuts", 567, 25.8, 16.1, 49.2, 8.5, "vegan", ["peanut"], {"tbsp": 9, "handful": 28}),
    ("peanut_butter", "Peanut butter", "nuts", 588, 25.0, 20.0, 50.0, 6.0, "vegan", ["peanut"], {"tbsp": 16}),
    ("almonds", "Almonds", "nuts", 579, 21.2, 21.6, 49.9, 12.5, "vegan", ["tree_nut"], {"piece": 1.2, "handful": 28}),
    ("walnuts", "Walnuts", "nuts", 654, 15.2, 13.7, 65.2, 6.7, "vegan", ["tree_nut"], {"half": 2, "handful": 28}),
    ("coconut_fresh", "Coconut (fresh)", "nuts", 354, 3.3, 15.2, 33.5, 9.0, "vegan", [], {"cup": 80}),
    ("oil_vegetable", "Cooking oil (any vegetable)", "fats", 884, 0.0, 0.0, 100.0, 0.0, "vegan", [], {"tbsp": 14, "tsp": 5}),
    # Fruits
    ("banana", "Banana", "fruits", 89, 1.1, 22.8, 0.3, 2.6, "vegan", [], {"small": 100, "medium": 118, "large": 136}),
    ("guava", "Guava", "fruits", 68, 2.6, 14.3, 1.0, 5.4, "vegan", [], {"medium": 100}),
    ("apple", "Apple", "fruits", 52, 0.3, 13.8, 0.2, 2.4, "vegan", [], {"medium": 182}),
    ("orange", "Orange", "fruits", 47, 0.9, 11.8, 0.1, 2.4, "vegan", [], {"medium": 130}),
    ("papaya", "Papaya", "fruits", 43, 0.5, 10.8, 0.3, 1.7, "vegan", [], {"cup": 145}),
    ("mango", "Mango", "fruits", 60, 0.8, 15.0, 0.4, 1.6, "vegan", [], {"medium": 200, "cup": 165}),
    ("watermelon", "Watermelon", "fruits", 30, 0.6, 7.6, 0.2, 0.4, "vegan", [], {"cup": 152}),
    ("pomegranate", "Pomegranate (arils)", "fruits", 83, 1.7, 18.7, 1.2, 4.0, "vegan", [], {"cup": 174}),
    ("grapes", "Grapes", "fruits", 69, 0.7, 18.1, 0.2, 0.9, "vegan", [], {"cup": 151}),
    ("dates", "Dates", "fruits", 282, 2.5, 75.0, 0.4, 8.0, "vegan", [], {"piece": 7}),
    # Vegetables
    ("mixed_vegetables", "Mixed vegetables (cooked)", "vegetables", 65, 2.9, 13.0, 0.2, 4.4, "vegan", [], {"katori": 150, "cup": 182}),
    ("spinach", "Spinach / palak", "vegetables", 23, 2.9, 3.6, 0.4, 2.2, "vegan", [], {"cup": 30}),
    ("tomato", "Tomato", "vegetables", 18, 0.9, 3.9, 0.2, 1.2, "vegan", [], {"medium": 123}),
    ("onion", "Onion", "vegetables", 40, 1.1, 9.3, 0.1, 1.7, "vegan", [], {"medium": 110}),
    ("cucumber", "Cucumber", "vegetables", 15, 0.7, 3.6, 0.1, 0.5, "vegan", [], {"medium": 200, "cup": 104}),
    ("carrot", "Carrot", "vegetables", 41, 0.9, 9.6, 0.2, 2.8, "vegan", [], {"medium": 61}),
    ("broccoli", "Broccoli", "vegetables", 34, 2.8, 6.6, 0.4, 2.6, "vegan", [], {"cup": 91}),
    ("cauliflower", "Cauliflower", "vegetables", 25, 1.9, 5.0, 0.3, 2.0, "vegan", [], {"cup": 107}),
    ("cabbage", "Cabbage", "vegetables", 25, 1.3, 5.8, 0.1, 2.5, "vegan", [], {"cup": 89}),
    ("green_peas", "Green peas", "vegetables", 81, 5.4, 14.5, 0.4, 5.7, "vegan", [], {"cup": 145}),
    ("capsicum", "Capsicum / bell pepper", "vegetables", 20, 0.9, 4.6, 0.2, 1.7, "vegan", [], {"medium": 120}),
    ("okra", "Okra / bhindi", "vegetables", 33, 1.9, 7.5, 0.2, 3.2, "vegan", [], {"cup": 100}),
    ("mushroom", "Mushroom", "vegetables", 22, 3.1, 3.3, 0.3, 1.0, "vegan", [], {"cup": 70}),
    ("green_beans", "Green beans", "vegetables", 31, 1.8, 7.0, 0.2, 2.7, "vegan", [], {"cup": 100}),
    ("bottle_gourd", "Bottle gourd / lauki", "vegetables", 14, 0.6, 3.4, 0.0, 0.5, "vegan", [], {"cup": 116}),
    # Other
    ("sugar", "Sugar", "other", 387, 0.0, 100.0, 0.0, 0.0, "vegan", [], {"tsp": 4, "tbsp": 12}),
    ("honey", "Honey", "other", 304, 0.3, 82.4, 0.0, 0.2, "vegetarian", [], {"tsp": 7, "tbsp": 21}),
    ("jaggery", "Jaggery / gur", "other", 383, 0.4, 98.0, 0.1, 0.0, "vegan", [], {"tsp": 5, "piece": 10}),
    ("chai", "Chai (milk tea with sugar)", "beverages", 45, 1.5, 6.5, 1.5, 0.0, "vegetarian", ["milk"], {"ml": 1, "cup": 150}),
    ("coffee_black", "Black coffee", "beverages", 2, 0.3, 0.0, 0.0, 0.0, "vegan", [], {"ml": 1, "cup": 240}),
    ("dark_chocolate", "Dark chocolate (70%)", "other", 598, 7.8, 45.9, 42.6, 10.9, "vegan", [], {"square": 10}),
    ("samosa", "Samosa", "snacks", 308, 5.0, 32.0, 17.6, 2.5, "vegan", ["gluten"], {"piece": 70}),
]

FOODS: list[dict] = [
    {
        "slug": r[0], "name": r[1], "category": r[2], "kcal": r[3], "protein": r[4], "carbs": r[5],
        "fat": r[6], "fiber": r[7], "diet": r[8], "allergens": r[9], "units": r[10],
    }
    for r in _RAW
]

# Pantry staples assumed available for cooking even if not listed in onboarding.
STAPLES = {"oil_vegetable", "onion", "tomato"}
