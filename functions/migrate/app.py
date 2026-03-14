import json
import sys

sys.path.insert(0, '/opt/python')
from db import get_table

STORES = [
    {'PK': 'STORE#store_001', 'SK': 'META', 'store_id': 'store_001', 'store_name': 'Surat Central', 'city': 'Surat', 'state': 'Gujarat', 'sq_ft': 2500, 'template': 'medium'},
    {'PK': 'STORE#store_002', 'SK': 'META', 'store_id': 'store_002', 'store_name': 'Ahmedabad Main', 'city': 'Ahmedabad', 'state': 'Gujarat', 'sq_ft': 5000, 'template': 'large'},
    {'PK': 'STORE#store_003', 'SK': 'META', 'store_id': 'store_003', 'store_name': 'Baroda Express', 'city': 'Vadodara', 'state': 'Gujarat', 'sq_ft': 1000, 'template': 'small'},
]

ZONES = [
    {'PK': 'STORE#store_001', 'SK': 'ZONE#z1', 'zone_id': 'z1', 'zone_name': 'Entry Zone', 'zone_type': 'hero', 'sq_ft': 400},
    {'PK': 'STORE#store_001', 'SK': 'ZONE#z2', 'zone_id': 'z2', 'zone_name': 'Left Aisle — Laundry', 'zone_type': 'aisle', 'sq_ft': 600},
    {'PK': 'STORE#store_001', 'SK': 'ZONE#z3', 'zone_id': 'z3', 'zone_name': 'Centre — Kitchen', 'zone_type': 'aisle', 'sq_ft': 580},
    {'PK': 'STORE#store_001', 'SK': 'ZONE#z4', 'zone_id': 'z4', 'zone_name': 'Right Aisle — Value', 'zone_type': 'aisle', 'sq_ft': 500},
    {'PK': 'STORE#store_001', 'SK': 'ZONE#z5', 'zone_id': 'z5', 'zone_name': 'Back Zone', 'zone_type': 'back', 'sq_ft': 420},
]

SKUS = [
    {'PK': 'SKU#ac_001', 'SK': 'META', 'sku_id': 'ac_001', 'sku_name': 'Inverter Split AC 1.5T', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-INV-1.5T-2024', 'price_tier': 'premium', 'price': 45000, 'margin_pct': 26, 'display_type': 'hero', 'campaign_tag': 'Summer Ready', 'floor_space': 300},
    {'PK': 'SKU#ac_002', 'SK': 'META', 'sku_id': 'ac_002', 'sku_name': 'Window AC 1T', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-WIN-1T-2024', 'price_tier': 'mid', 'price': 32000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 300},
    {'PK': 'SKU#ac_003', 'SK': 'META', 'sku_id': 'ac_003', 'sku_name': 'Portable AC 1.2T', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-PORT-1.2T', 'price_tier': 'budget', 'price': 22000, 'margin_pct': 11, 'display_type': 'standard', 'floor_space': 300},
    {'PK': 'SKU#flw_001', 'SK': 'META', 'sku_id': 'flw_001', 'sku_name': 'Front Load Washer 8kg', 'category': 'Front Load Washer', 'cat_id': 'cat_flw', 'model_no': 'FLW-8K-INVERT', 'price_tier': 'premium', 'price': 42000, 'margin_pct': 22, 'display_type': 'hero', 'floor_space': 200},
    {'PK': 'SKU#flw_002', 'SK': 'META', 'sku_id': 'flw_002', 'sku_name': 'Front Load Washer 6kg', 'category': 'Front Load Washer', 'cat_id': 'cat_flw', 'model_no': 'FLW-6K-STD', 'price_tier': 'mid', 'price': 24000, 'margin_pct': 16, 'display_type': 'standard', 'floor_space': 200},
    {'PK': 'SKU#tlw_001', 'SK': 'META', 'sku_id': 'tlw_001', 'sku_name': 'Fully Auto Top Load 7kg', 'category': 'Top Load Washer', 'cat_id': 'cat_tlw', 'model_no': 'TLW-7K-FA', 'price_tier': 'mid', 'price': 18000, 'margin_pct': 17, 'display_type': 'hero', 'floor_space': 175},
    {'PK': 'SKU#tlw_002', 'SK': 'META', 'sku_id': 'tlw_002', 'sku_name': 'Semi Auto Top Load 6.5kg', 'category': 'Top Load Washer', 'cat_id': 'cat_tlw', 'model_no': 'TLW-6.5K-SA', 'price_tier': 'budget', 'price': 9000, 'margin_pct': 10, 'display_type': 'standard', 'floor_space': 175},
    {'PK': 'SKU#dry_001', 'SK': 'META', 'sku_id': 'dry_001', 'sku_name': 'Heat Pump Dryer 8kg', 'category': 'Clothes Dryers', 'cat_id': 'cat_dry', 'model_no': 'DRY-HP-8K', 'price_tier': 'premium', 'price': 52000, 'margin_pct': 24, 'display_type': 'hero', 'floor_space': 125},
    {'PK': 'SKU#wdr_001', 'SK': 'META', 'sku_id': 'wdr_001', 'sku_name': 'Washer Dryer Combo 7kg', 'category': 'Washer Dryer Refresher', 'cat_id': 'cat_wdr', 'model_no': 'WDR-COMBO-7K', 'price_tier': 'mid', 'price': 28000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 125},
    {'PK': 'SKU#ddf_001', 'SK': 'META', 'sku_id': 'ddf_001', 'sku_name': 'French Door Fridge 500L', 'category': 'Double Door Fridge', 'cat_id': 'cat_ddf', 'model_no': 'DDF-FD-500', 'price_tier': 'premium', 'price': 75000, 'margin_pct': 25, 'display_type': 'hero', 'campaign_tag': 'Summer Ready', 'floor_space': 250},
    {'PK': 'SKU#ddf_002', 'SK': 'META', 'sku_id': 'ddf_002', 'sku_name': 'Side-by-Side Fridge 450L', 'category': 'Double Door Fridge', 'cat_id': 'cat_ddf', 'model_no': 'DDF-SBS-450', 'price_tier': 'mid', 'price': 45000, 'margin_pct': 19, 'display_type': 'standard', 'floor_space': 250},
    {'PK': 'SKU#sdf_001', 'SK': 'META', 'sku_id': 'sdf_001', 'sku_name': 'Single Door Frost-Free 250L', 'category': 'Single Door Fridge', 'cat_id': 'cat_sdf', 'model_no': 'SDF-FF-250', 'price_tier': 'mid', 'price': 16000, 'margin_pct': 15, 'display_type': 'standard', 'floor_space': 140},
    {'PK': 'SKU#sdf_002', 'SK': 'META', 'sku_id': 'sdf_002', 'sku_name': 'Single Door Direct Cool 180L', 'category': 'Single Door Fridge', 'cat_id': 'cat_sdf', 'model_no': 'SDF-DC-180', 'price_tier': 'budget', 'price': 9000, 'margin_pct': 10, 'display_type': 'standard', 'floor_space': 140},
    {'PK': 'SKU#dish_001', 'SK': 'META', 'sku_id': 'dish_001', 'sku_name': 'Freestanding Dishwasher 12P', 'category': 'Dishwasher', 'cat_id': 'cat_dish', 'model_no': 'DW-FS-12P', 'price_tier': 'mid', 'price': 35000, 'margin_pct': 20, 'display_type': 'hero', 'floor_space': 100},
    {'PK': 'SKU#oven_001', 'SK': 'META', 'sku_id': 'oven_001', 'sku_name': 'Built-in Steam Oven 45L', 'category': 'Steam Oven', 'cat_id': 'cat_oven', 'model_no': 'SO-BI-45L', 'price_tier': 'premium', 'price': 65000, 'margin_pct': 30, 'display_type': 'hero', 'floor_space': 80},
    {'PK': 'SKU#oven_002', 'SK': 'META', 'sku_id': 'oven_002', 'sku_name': 'Countertop Steam Oven 28L', 'category': 'Steam Oven', 'cat_id': 'cat_oven', 'model_no': 'SO-CT-28L', 'price_tier': 'budget', 'price': 20000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 80},
]


def handler(event, context):
    table = get_table()
    seeded = 0
    with table.batch_writer() as batch:
        for item in STORES + ZONES + SKUS:
            cleaned = {k: v for k, v in item.items() if v is not None}
            batch.put_item(Item=cleaned)
            seeded += 1
    return {
        'statusCode': 200,
        'body': json.dumps({'seeded': seeded, 'message': 'Migrate complete'})
    }
