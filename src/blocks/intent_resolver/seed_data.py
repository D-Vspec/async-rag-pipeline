from typing import TypedDict, List

class SeedExampleBase(TypedDict):
    domain: str
    intent_hints: List[str]


class SeedExample(SeedExampleBase, total=False):
    query: str
    embedding_text: str
    item_id: str
    item_name: str
    brand_name: str
    product_id: int
    product_name: str
    product_model: str
    product_description: str
    product_price: str
    product_score: str
    category: str


SEED_EXAMPLES: List[SeedExample] = [
    {
        "query": "what is the price of zephyr g14",
        "domain": "laptops",
        "intent_hints": [
            "shopping",
            "price_lookup",
            "laptops",
            "brand:asus",
            "product_model:zephyr_g14",
            "item_name:asus_rog_zephyrus_g14",
            "product_name:asus_rog_zephyrus_g14",
            "category:laptops",
        ],
        "item_id": "1",
        "item_name": "ASUS ROG Zephyrus G14",
        "brand_name": "ASUS",
        "product_id": 1,
        "product_name": "ASUS ROG Zephyrus G14",
        "product_model": "Zephyr G14",
        "product_description": "14-inch gaming laptop with Ryzen CPU and RTX graphics.",
        "product_price": "1099.99",
        "product_score": "0.9820",
        "category": "laptops",
    },
    {
        "query": "what is the price of legion slim 5",
        "domain": "laptops",
        "intent_hints": [
            "shopping",
            "price_lookup",
            "laptops",
            "brand:lenovo",
            "product_model:legion_slim_5",
            "item_name:lenovo_legion_slim_5",
            "product_name:lenovo_legion_slim_5",
            "category:laptops",
        ],
        "item_id": "2",
        "item_name": "Lenovo Legion Slim 5",
        "brand_name": "Lenovo",
        "product_id": 2,
        "product_name": "Lenovo Legion Slim 5",
        "product_model": "Legion Slim 5",
        "product_description": "Slim gaming laptop focused on performance and thermals.",
        "product_price": "1149.00",
        "product_score": "0.9750",
        "category": "laptops",
    },
    {
        "query": "what is the price of tuf a15",
        "domain": "laptops",
        "intent_hints": [
            "shopping",
            "price_lookup",
            "laptops",
            "brand:asus",
            "product_model:tuf_a15",
            "item_name:asus_tuf_a15",
            "product_name:asus_tuf_a15",
            "category:laptops",
        ],
        "item_id": "3",
        "item_name": "ASUS TUF A15",
        "brand_name": "ASUS",
        "product_id": 3,
        "product_name": "ASUS TUF A15",
        "product_model": "TUF A15",
        "product_description": "Affordable 15-inch gaming laptop with strong value.",
        "product_price": "999.00",
        "product_score": "0.9510",
        "category": "laptops",
    },
    {
        "query": "what is the price of nitro 16",
        "domain": "laptops",
        "intent_hints": [
            "shopping",
            "price_lookup",
            "laptops",
            "brand:acer",
            "product_model:nitro_16",
            "item_name:acer_nitro_16",
            "product_name:acer_nitro_16",
            "category:laptops",
        ],
        "item_id": "4",
        "item_name": "Acer Nitro 16",
        "brand_name": "Acer",
        "product_id": 4,
        "product_name": "Acer Nitro 16",
        "product_model": "Nitro 16",
        "product_description": "16-inch gaming laptop tuned for budget-conscious buyers.",
        "product_price": "949.00",
        "product_score": "0.9340",
        "category": "laptops",
    },
]
