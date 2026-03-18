import json
import sys

sys.path.insert(0, '/opt/python')
from db import get_table

STORES = [
    {'store_id': 'store_001', 'store_name': 'Surat', 'city': 'Surat', 'state': 'Gujarat', 'sq_ft': 2500, 'template': 'medium'},
    {'store_id': 'store_002', 'store_name': 'Ahmedabad', 'city': 'Ahmedabad', 'state': 'Gujarat', 'sq_ft': 5000, 'template': 'large'},
    {'store_id': 'store_003', 'store_name': 'Baroda', 'city': 'Vadodara', 'state': 'Gujarat', 'sq_ft': 1000, 'template': 'small'},
]

ZONES = [
    {'store_id': 'store_001', 'zone_id': 'z1', 'zone_name': 'Entry Zone', 'zone_type': 'hero', 'sq_ft': 400},
    {'store_id': 'store_001', 'zone_id': 'z2', 'zone_name': 'Left Aisle', 'zone_type': 'aisle', 'sq_ft': 600},
    {'store_id': 'store_001', 'zone_id': 'z3', 'zone_name': 'Centre', 'zone_type': 'aisle', 'sq_ft': 580},
    {'store_id': 'store_001', 'zone_id': 'z4', 'zone_name': 'Right Aisle', 'zone_type': 'aisle', 'sq_ft': 500},
    {'store_id': 'store_001', 'zone_id': 'z5', 'zone_name': 'Back Zone', 'zone_type': 'back', 'sq_ft': 420},
]

SKUS = [
    # ── Air Conditioner (cat_ac) ─────────────────────────────────────────────
    {'sku_id': 'ac_001', 'sku_name': 'Samsung WindFree 1.5T Inverter Split AC', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-INV-1.5T-2024', 'price': 45000, 'margin_pct': 26, 'display_type': 'hero', 'floor_space': 120},
    {'sku_id': 'ac_002', 'sku_name': 'Voltas 1T Window AC', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-WIN-1T-2024', 'price': 32000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 100},
    {'sku_id': 'ac_003', 'sku_name': 'LG 1.2T Portable AC', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-PORT-1.2T', 'price': 22000, 'margin_pct': 11, 'display_type': 'standard', 'floor_space': 80},
    {'sku_id': 'ac_004', 'sku_name': 'Daikin 2T Floor Standing AC', 'category': 'Air Conditioner', 'cat_id': 'cat_ac', 'model_no': 'AC-FS-2T-2024', 'price': 68000, 'margin_pct': 22, 'display_type': 'hero', 'floor_space': 140},
    # ── Front Load Washer (cat_flw) ──────────────────────────────────────────
    {'sku_id': 'flw_001', 'sku_name': 'IFB Senator Plus 8kg Front Load', 'category': 'Front Load Washer', 'cat_id': 'cat_flw', 'model_no': 'FLW-8K-INVERT', 'price': 42000, 'margin_pct': 22, 'display_type': 'hero', 'floor_space': 80},
    {'sku_id': 'flw_002', 'sku_name': 'Bosch WAJ2426 6kg Front Load', 'category': 'Front Load Washer', 'cat_id': 'cat_flw', 'model_no': 'FLW-6K-STD', 'price': 24000, 'margin_pct': 16, 'display_type': 'standard', 'floor_space': 70},
    {'sku_id': 'flw_003', 'sku_name': 'Samsung WW70T 7kg Front Load', 'category': 'Front Load Washer', 'cat_id': 'cat_flw', 'model_no': 'FLW-7K-SAM', 'price': 30000, 'margin_pct': 19, 'display_type': 'standard', 'floor_space': 75},
    # ── Top Load Washer (cat_tlw) ────────────────────────────────────────────
    {'sku_id': 'tlw_001', 'sku_name': 'Samsung WA70A 7kg Top Load', 'category': 'Top Load Washer', 'cat_id': 'cat_tlw', 'model_no': 'TLW-7K-FA', 'price': 18000, 'margin_pct': 17, 'display_type': 'hero', 'floor_space': 60},
    {'sku_id': 'tlw_002', 'sku_name': 'Whirlpool Ace 6.5kg Semi-Auto', 'category': 'Top Load Washer', 'cat_id': 'cat_tlw', 'model_no': 'TLW-6.5K-SA', 'price': 9000, 'margin_pct': 10, 'display_type': 'standard', 'floor_space': 55},
    {'sku_id': 'tlw_003', 'sku_name': 'LG T80SPSF2Z 8kg Top Load', 'category': 'Top Load Washer', 'cat_id': 'cat_tlw', 'model_no': 'TLW-8K-LG', 'price': 22000, 'margin_pct': 15, 'display_type': 'standard', 'floor_space': 60},
    # ── Clothes Dryer (cat_dry) ──────────────────────────────────────────────
    {'sku_id': 'dry_001', 'sku_name': 'Bosch WQG245 8kg Heat Pump Dryer', 'category': 'Clothes Dryer', 'cat_id': 'cat_dry', 'model_no': 'DRY-HP-8K', 'price': 52000, 'margin_pct': 24, 'display_type': 'hero', 'floor_space': 70},
    {'sku_id': 'dry_002', 'sku_name': 'IFB TurboDry 5.5kg Dryer', 'category': 'Clothes Dryer', 'cat_id': 'cat_dry', 'model_no': 'DRY-TD-5.5K', 'price': 28000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 60},
    # ── Washer Dryer Combo (cat_wdr) ─────────────────────────────────────────
    {'sku_id': 'wdr_001', 'sku_name': 'LG FHD0905 7kg Washer Dryer Combo', 'category': 'Washer Dryer Combo', 'cat_id': 'cat_wdr', 'model_no': 'WDR-COMBO-7K', 'price': 28000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 75},
    {'sku_id': 'wdr_002', 'sku_name': 'Samsung WD80T 8kg Washer Dryer', 'category': 'Washer Dryer Combo', 'cat_id': 'cat_wdr', 'model_no': 'WDR-8K-SAM', 'price': 48000, 'margin_pct': 20, 'display_type': 'hero', 'floor_space': 80},
    # ── Double Door Fridge (cat_ddf) ─────────────────────────────────────────
    {'sku_id': 'ddf_001', 'sku_name': 'LG 500L French Door Refrigerator', 'category': 'Double Door Fridge', 'cat_id': 'cat_ddf', 'model_no': 'DDF-FD-500', 'price': 75000, 'margin_pct': 25, 'display_type': 'hero', 'floor_space': 110},
    {'sku_id': 'ddf_002', 'sku_name': 'Samsung 450L Side-by-Side Refrigerator', 'category': 'Double Door Fridge', 'cat_id': 'cat_ddf', 'model_no': 'DDF-SBS-450', 'price': 45000, 'margin_pct': 19, 'display_type': 'standard', 'floor_space': 100},
    {'sku_id': 'ddf_003', 'sku_name': 'Whirlpool 340L Frost Free Double Door', 'category': 'Double Door Fridge', 'cat_id': 'cat_ddf', 'model_no': 'DDF-FF-340', 'price': 32000, 'margin_pct': 17, 'display_type': 'standard', 'floor_space': 90},
    # ── Single Door Fridge (cat_sdf) ─────────────────────────────────────────
    {'sku_id': 'sdf_001', 'sku_name': 'Whirlpool 250L Frost Free Refrigerator', 'category': 'Single Door Fridge', 'cat_id': 'cat_sdf', 'model_no': 'SDF-FF-250', 'price': 16000, 'margin_pct': 15, 'display_type': 'standard', 'floor_space': 50},
    {'sku_id': 'sdf_002', 'sku_name': 'Godrej Edge 180L Direct Cool', 'category': 'Single Door Fridge', 'cat_id': 'cat_sdf', 'model_no': 'SDF-DC-180', 'price': 9000, 'margin_pct': 10, 'display_type': 'standard', 'floor_space': 45},
    {'sku_id': 'sdf_003', 'sku_name': 'Samsung 210L Frost Free', 'category': 'Single Door Fridge', 'cat_id': 'cat_sdf', 'model_no': 'SDF-FF-210', 'price': 14000, 'margin_pct': 14, 'display_type': 'standard', 'floor_space': 50},
    # ── Dishwasher (cat_dish) ────────────────────────────────────────────────
    {'sku_id': 'dish_001', 'sku_name': 'Bosch 12-Place Freestanding Dishwasher', 'category': 'Dishwasher', 'cat_id': 'cat_dish', 'model_no': 'DW-FS-12P', 'price': 35000, 'margin_pct': 20, 'display_type': 'hero', 'floor_space': 50},
    {'sku_id': 'dish_002', 'sku_name': 'IFB Neptune VX 12-Place Dishwasher', 'category': 'Dishwasher', 'cat_id': 'cat_dish', 'model_no': 'DW-NVX-12P', 'price': 30000, 'margin_pct': 18, 'display_type': 'standard', 'floor_space': 50},
    # ── Microwave Oven (cat_mwo) ─────────────────────────────────────────────
    {'sku_id': 'mwo_001', 'sku_name': 'Samsung 32L Convection Microwave', 'category': 'Microwave Oven', 'cat_id': 'cat_mwo', 'model_no': 'MW-CONV-32L', 'price': 16000, 'margin_pct': 22, 'display_type': 'hero', 'floor_space': 20},
    {'sku_id': 'mwo_002', 'sku_name': 'LG 28L Charcoal Convection Microwave', 'category': 'Microwave Oven', 'cat_id': 'cat_mwo', 'model_no': 'MW-CHAR-28L', 'price': 14000, 'margin_pct': 20, 'display_type': 'standard', 'floor_space': 20},
    {'sku_id': 'mwo_003', 'sku_name': 'IFB 20L Solo Microwave', 'category': 'Microwave Oven', 'cat_id': 'cat_mwo', 'model_no': 'MW-SOLO-20L', 'price': 6500, 'margin_pct': 15, 'display_type': 'standard', 'floor_space': 15},
    # ── Water Purifier (cat_wp) ──────────────────────────────────────────────
    {'sku_id': 'wp_001', 'sku_name': 'Kent Grand Plus 9L RO+UV Purifier', 'category': 'Water Purifier', 'cat_id': 'cat_wp', 'model_no': 'WP-KENT-9L', 'price': 18000, 'margin_pct': 28, 'display_type': 'hero', 'floor_space': 15},
    {'sku_id': 'wp_002', 'sku_name': 'Aquaguard Aura 7L RO+UV Purifier', 'category': 'Water Purifier', 'cat_id': 'cat_wp', 'model_no': 'WP-AG-7L', 'price': 15000, 'margin_pct': 25, 'display_type': 'standard', 'floor_space': 15},
    {'sku_id': 'wp_003', 'sku_name': 'Pureit Ultima 10L RO+UV Purifier', 'category': 'Water Purifier', 'cat_id': 'cat_wp', 'model_no': 'WP-PU-10L', 'price': 12000, 'margin_pct': 22, 'display_type': 'standard', 'floor_space': 15},
    # ── Television (cat_tv) ──────────────────────────────────────────────────
    {'sku_id': 'tv_001', 'sku_name': 'Samsung 55" Crystal 4K Smart TV', 'category': 'Television', 'cat_id': 'cat_tv', 'model_no': 'TV-SAM-55-4K', 'price': 48000, 'margin_pct': 16, 'display_type': 'hero', 'floor_space': 40},
    {'sku_id': 'tv_002', 'sku_name': 'LG 43" UHD Smart TV', 'category': 'Television', 'cat_id': 'cat_tv', 'model_no': 'TV-LG-43-UHD', 'price': 32000, 'margin_pct': 14, 'display_type': 'standard', 'floor_space': 30},
    {'sku_id': 'tv_003', 'sku_name': 'Sony Bravia 65" OLED Smart TV', 'category': 'Television', 'cat_id': 'cat_tv', 'model_no': 'TV-SONY-65-OLED', 'price': 120000, 'margin_pct': 18, 'display_type': 'hero', 'floor_space': 50},
    # ── Kitchen Chimney (cat_chim) ───────────────────────────────────────────
    {'sku_id': 'chim_001', 'sku_name': 'Elica 90cm Auto-Clean Chimney', 'category': 'Kitchen Chimney', 'cat_id': 'cat_chim', 'model_no': 'CH-ELICA-90', 'price': 14000, 'margin_pct': 30, 'display_type': 'hero', 'floor_space': 20},
    {'sku_id': 'chim_002', 'sku_name': 'Faber 60cm Hood Chimney', 'category': 'Kitchen Chimney', 'cat_id': 'cat_chim', 'model_no': 'CH-FABER-60', 'price': 8000, 'margin_pct': 25, 'display_type': 'standard', 'floor_space': 15},
]


def handler(event, context):
    stores_table = get_table('STORES_TABLE')
    zones_table = get_table('ZONES_TABLE')
    skus_table = get_table('SKUS_TABLE')
    seeded = 0

    with stores_table.batch_writer() as batch:
        for item in STORES:
            batch.put_item(Item=item)
            seeded += 1

    with zones_table.batch_writer() as batch:
        for item in ZONES:
            batch.put_item(Item=item)
            seeded += 1

    with skus_table.batch_writer() as batch:
        for item in SKUS:
            batch.put_item(Item=item)
            seeded += 1

    return {
        'statusCode': 200,
        'body': json.dumps({'seeded': seeded, 'message': 'Migrate complete'})
    }
