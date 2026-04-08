import json
import re
from typing import Any, Dict, List

import pandas as pd
import requests


# ------------------------------------------------------------
# Нормализаторы (по заданию)
# ------------------------------------------------------------
def normalize_display_type(raw: str) -> str:
    if not raw:
        return "Статика"
    raw = raw.lower()
    if any(x in raw for x in ["призматрон", "призмавижн"]):
        return "Призматрон"
    if "скролл" in raw:
        return "Скроллер"
    if any(x in raw for x in ["led", "светодиодный", "экран"]):
        return "Видеоэкран"
    return "Статика"


def normalize_construction_format(raw: str) -> str:
    if not raw:
        return "Нетиповые форматы"
    raw = raw.lower()
    mapping = {
        "билборд": "Билборды",
        "арка": "Арки",
        "путепровод": "Мосты",
        "брандмауэр": "Брандмауэры",
        "ситиборд": "Ситиборды",
        "световой короб": "Сити-форматы",
        "юнипол": "Нетиповые форматы",
        "мегаборд": "Нетиповые форматы",
    }
    for k, v in mapping.items():
        if k in raw:
            return v
    return "Нетиповые форматы"


def normalize_size(raw: str) -> str:
    if not raw:
        return None
    cleaned = re.sub(r"[^\d\.,хx*]", "", raw.lower().replace(",", "."))
    cleaned = re.sub(r"[хx*]", "x", cleaned)
    cleaned = cleaned.replace(",", ".")
    cleaned = re.sub(r"\.+", ".", cleaned)
    if "x" in cleaned:
        parts = cleaned.split("x")
        if len(parts) == 2:
            try:
                w = float(parts[0])
                h = float(parts[1])
                w_str = str(int(w)) if w.is_integer() else str(w)
                h_str = str(int(h)) if h.is_integer() else str(h)
                return f"{w_str}x{h_str}"
            except Exception:
                pass
    return cleaned if cleaned else None


# ------------------------------------------------------------
# Загрузка данных
# ------------------------------------------------------------
def fetch_objects(city: str = "Минск") -> List[Dict[str, Any]]:
    url = "https://boards.by/local/ajax/map.php"
    params = {"action": "getObjects", "city": city}
    headers = {"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest"}
    resp = requests.get(url, params=params, headers=headers)
    resp.raise_for_status()
    data = resp.json()
    # API возвращает словарь {id: объект, ...} – превращаем в список
    if isinstance(data, dict):
        return list(data.values())
    return data


# ------------------------------------------------------------
# Универсальный поиск значения по ключу (без учёта регистра)
# ------------------------------------------------------------
def get_field(obj: Dict, *possible_keys) -> Any:
    for key in possible_keys:
        if key in obj:
            return obj[key]
    return None


# ------------------------------------------------------------
# Парсинг одного объекта в список сторон
# ------------------------------------------------------------
def parse_object(obj: Dict) -> List[Dict]:
    sides = []
    gid_base = str(obj.get("ID", ""))
    address = obj.get("NAME", "")
    # Координаты: могут быть в PROPERTY_LONGITUDE_VALUE / PROPERTY_LATITUDE_VALUE
    lon = get_field(obj, "PROPERTY_LONGITUDE_VALUE", "LONGITUDE", "lon", "lng")
    lat = get_field(obj, "PROPERTY_LATITUDE_VALUE", "LATITUDE", "lat")
    try:
        lon = float(lon) if lon else 0.0
    except Exception:
        lon = 0.0
    try:
        lat = float(lat) if lat else 0.0
    except Exception:
        lat = 0.0

    # Детальные поля
    raw_format = get_field(
        obj, "PROPERTY_FORMAT_VALUE", "PROPERTY_TYPE_VALUE", "FORMAT", "TYPE"
    )
    raw_display = get_field(obj, "PROPERTY_DISPLAY_TYPE_VALUE", "DISPLAY_TYPE")
    raw_lighting = get_field(obj, "PROPERTY_LIGHTING_VALUE", "LIGHTING")
    raw_size = get_field(obj, "PROPERTY_SIZE_VALUE", "SIZE")
    raw_material = get_field(obj, "PROPERTY_MATERIAL_VALUE", "MATERIAL")

    # Стороны: могут быть в PROPERTY_SIDES_VALUE или отсутствовать
    sides_raw = get_field(obj, "PROPERTY_SIDES_VALUE", "SIDES")
    if not sides_raw:
        sides_raw = [{}]  # если сторон нет, создаём одну пустую сторону
    elif isinstance(sides_raw, dict):
        # иногда sides_raw может быть словарём {0: {...}, 1: {...}}
        sides_raw = list(sides_raw.values())
    elif not isinstance(sides_raw, list):
        sides_raw = [sides_raw]

    for idx, side in enumerate(sides_raw):
        side_name = side.get("NAME") or side.get("name") or f"Сторона {chr(65+idx)}"
        side_record = {
            "gid": f"{gid_base}_{idx+1}",
            "address": address,
            "name": side_name,
            "lon": lon,
            "lat": lat,
            "construction_format": normalize_construction_format(raw_format),
            "display_type": normalize_display_type(raw_display),
            "lighting": bool(raw_lighting) if raw_lighting is not None else None,
            "size": normalize_size(raw_size),
            "material": raw_material if raw_material else None,
        }
        sides.append(side_record)
    return sides


# ------------------------------------------------------------
# Основная функция
# ------------------------------------------------------------
def main():
    print("Загрузка данных с boards.by...")
    raw_objects = fetch_objects("Минск")
    print(f"Получено объектов: {len(raw_objects)}")

    # Для отладки: выведем ключи первого объекта
    if raw_objects:
        print("\nКлючи первого объекта:")
        for key in sorted(raw_objects[0].keys()):
            print(f"  {key}: {type(raw_objects[0][key])}")
        print("\nПример значений:")
        for key in [
            "ID",
            "NAME",
            "PROPERTY_FORMAT_VALUE",
            "PROPERTY_SIZE_VALUE",
            "PROPERTY_SIDES_VALUE",
        ]:
            val = raw_objects[0].get(key, "НЕТ")
            print(f"  {key} = {val}")

    all_sides = []
    for obj in raw_objects:
        sides = parse_object(obj)
        all_sides.extend(sides)

    print(f"\nСобрано сторон: {len(all_sides)}")

    # Сохраняем JSON
    with open("result.json", "w", encoding="utf-8") as f:
        json.dump({"construction_sides": all_sides}, f, ensure_ascii=False, indent=2)

    # Сохраняем Excel
    df = pd.DataFrame(all_sides)
    df.to_excel("result.xlsx", index=False)

    print("Готово: result.json, result.xlsx")


if __name__ == "__main__":
    main()
