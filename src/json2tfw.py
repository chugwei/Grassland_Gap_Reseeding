#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
json2tfw.py

根据多种 JSON 格式生成 .tfw 世界文件（6 行），以便上传到 DJI 智慧农业等平台。

本脚本的策略（按优先级）：
1) 如果 JSON 中的 "data" 数组包含有效的点（有 latitude/longitude），脚本会用这些点计算 bbox（xmin,xmax,ymin,ymax）。
   此时你必须提供图片像素尺寸 --width 和 --height（或 JSON 内含 width/height）。
2) 如果未发现点，但 JSON 顶层包含 lat/lng（非 0 或非 -1），脚本可把它作为图像的 upper-left（左上）或 center（中心），
   行为由 --coord-mode 指定（默认 upper-left）。此方式需要提供 --pixel-size（单位与经纬度相同，通常 degree/px）。
3) 如果 JSON 包含 GDAL 风格的 geotransform（geotransform/transform）或直接提供 pixel_size_x 等参数，会优先使用它们。
如果无法找到足够的地理信息，脚本会报错并给出可行选项提示。

注意：
- 世界文件第4行（E）通常为负值（表示图像从上到下纬度/坐标递减，north-up）。
- 使用经纬度（degree）作为世界文件坐标是允许的，但上传平台是否接受取决于目标平台的坐标系统（通常需要投影坐标，如 UTM/平面坐标）。
"""

import argparse
import json
from pathlib import Path
import sys
from typing import Tuple, Optional, List

def write_tfw(path: Path, A: float, D: float, B: float, E: float, C: float, F: float):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        for v in (A, D, B, E, C, F):
            # 保留足够小数位
            f.write(f"{v:.12f}\n")

def parse_geotransform(gt: List[float]) -> Tuple[float,float,float,float,float,float]:
    if len(gt) != 6:
        raise ValueError("geotransform must have 6 elements")
    GT0, GT1, GT2, GT3, GT4, GT5 = map(float, gt)
    A = GT1
    D = GT2
    B = GT4
    E = GT5
    C = GT0 + GT1 * 0.5 + GT2 * 0.5
    F = GT3 + GT4 * 0.5 + GT5 * 0.5
    return A, D, B, E, C, F

def parse_bbox_with_size(bbox: List[float], width: int, height: int) -> Tuple[float,float,float,float,float,float]:
    if len(bbox) != 4:
        raise ValueError("bbox must be [xmin, ymin, xmax, ymax]")
    xmin, ymin, xmax, ymax = map(float, bbox)
    if width <= 0 or height <= 0:
        raise ValueError("width and height must be positive")
    pixel_x = (xmax - xmin) / float(width)
    pixel_y = (ymax - ymin) / float(height)  # positive in coordinate units per pixel
    A = pixel_x
    D = 0.0
    B = 0.0
    E = -pixel_y
    C = xmin + pixel_x / 2.0
    F = ymax - pixel_y / 2.0
    return A, D, B, E, C, F

def parse_direct_params(d: dict) -> Tuple[float,float,float,float,float,float]:
    # 需要 pixel_size_x, pixel_size_y, upper_left_x, upper_left_y
    try:
        pixel_x = float(d['pixel_size_x'])
        pixel_y = float(d['pixel_size_y'])
        ulx = float(d['upper_left_x'])
        uly = float(d['upper_left_y'])
    except KeyError as e:
        raise ValueError(f"missing key: {e}")
    A = pixel_x
    D = float(d.get('rotation_x', 0.0))
    B = float(d.get('rotation_y', 0.0))
    E = -abs(pixel_y)
    C = ulx + pixel_x / 2.0 + D * 0.5
    F = uly + B * 0.5 + E * 0.5
    return A, D, B, E, C, F

def extract_points_from_data(data) -> List[Tuple[float,float]]:
    pts = []
    if not isinstance(data, list):
        return pts
    for item in data:
        if not isinstance(item, dict):
            continue
        # 支持多种键名：latitude/longitude 或 lat/lng
        lat = None
        lon = None
        if 'latitude' in item and 'longitude' in item:
            try:
                lat = float(item['latitude'])
                lon = float(item['longitude'])
            except:
                lat = lon = None
        elif 'lat' in item and 'lng' in item:
            try:
                lat = float(item['lat'])
                lon = float(item['lng'])
            except:
                lat = lon = None
        elif 'lat' in item and 'lon' in item:
            try:
                lat = float(item['lat'])
                lon = float(item['lon'])
            except:
                lat = lon = None
        # ignore invalid placeholder values like -1 or 0 if they are placeholders
        if lat is None or lon is None:
            continue
        # consider valid if not -1 and not 0 (0 may be real but often placeholder in your sample) — we keep 0 only if it's meaningful
        if lat == -1 or lon == -1:
            continue
        pts.append((float(lon), float(lat)))  # x=lon, y=lat
    return pts

def bbox_from_points(pts: List[Tuple[float,float]]) -> Optional[List[float]]:
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    return [xmin, ymin, xmax, ymax]

def main():
    parser = argparse.ArgumentParser(description="Convert JSON -> .tfw (world file) for DJI platform")
    parser.add_argument("-i", "--input", required=True, help="input JSON file")
    parser.add_argument("-o", "--output", required=True, help="output .tfw file path")
    parser.add_argument("--width", type=int, help="image width in pixels (required for bbox->tfw)")
    parser.add_argument("--height", type=int, help="image height in pixels (required for bbox->tfw)")
    parser.add_argument("--pixel-size", type=float, help="pixel size in coordinate units (e.g. degree/pixel). Required if using single coord as upper-left or center")
    parser.add_argument("--coord-mode", choices=['upper-left','center'], default='upper-left',
                        help="If JSON contains a single coord (lat/lng), treat it as upper-left or center. Default upper-left.")
    args = parser.parse_args()

    inp = Path(args.input)
    outp = Path(args.output)
    if not inp.exists():
        print(f"ERROR: input file not found: {inp}", file=sys.stderr)
        sys.exit(2)

    with open(inp, 'r', encoding='utf-8') as f:
        data = json.load(f)

    tfw = None
    # 1. direct geotransform if present
    for key in ('geotransform','transform','geo_transform','geoTransform'):
        if key in data:
            try:
                tfw = parse_geotransform(data[key])
                print(f"Using geotransform from key '{key}'")
                break
            except Exception as e:
                print(f"Found '{key}' but failed to parse: {e}", file=sys.stderr)

    # 2. direct param fields
    if tfw is None:
        try:
            if all(k in data for k in ('pixel_size_x','pixel_size_y','upper_left_x','upper_left_y')):
                tfw = parse_direct_params(data)
                print("Using direct pixel/upper-left params from JSON")
        except Exception as e:
            print(f"Failed to parse direct params: {e}", file=sys.stderr)

    # 3. try to build bbox from data array (common for prescription maps)
    if tfw is None and 'data' in data:
        pts = extract_points_from_data(data['data'])
        if pts:
            bbox = bbox_from_points(pts)
            if bbox:
                w = data.get('width') or args.width
                h = data.get('height') or args.height
                if w is None or h is None:
                    print("Found point cloud in JSON but width/height missing. Provide --width and --height (or include in JSON).", file=sys.stderr)
                else:
                    try:
                        tfw = parse_bbox_with_size(bbox, int(w), int(h))
                        print("Using bbox computed from 'data' points")
                    except Exception as e:
                        print(f"Failed parse bbox+size: {e}", file=sys.stderr)

    # 4. if no points but top-level lat/lng exist (your sample), allow using them
    if tfw is None:
        # prefer explicit lon/lat names
        lat = None
        lon = None
        for k in ('latitude','lat'):
            if k in data and isinstance(data[k], (int,float)):
                lat = float(data[k])
                break
        for k in ('longitude','lng','lon'):
            if k in data and isinstance(data[k], (int,float)):
                lon = float(data[k])
                break
        # treat 0 or -1 as potentially placeholder — if they are default placeholders, still allow with explicit flags
        if lat is not None and lon is not None:
            # If both are placeholder-like and user provided nothing else, warn
            if (lat in (0.0, -1.0) and lon in (0.0, -1.0)) and args.pixel_size is None:
                print("Top-level lat/lng look like placeholders (0 or -1). To force use them, provide --pixel-size.", file=sys.stderr)
            # Need pixel-size or width+height to build tfw
            if args.pixel_size is not None:
                pixel = float(args.pixel_size)
                # If coord-mode center, we need to compute upper-left from center:
                if args.coord_mode == 'center':
                    # require width and height to compute ulx,uly
                    if args.width is None or args.height is None:
                        print("When using coord-mode 'center' you must provide --width and --height to compute upper-left.", file=sys.stderr)
                    else:
                        half_w = args.width / 2.0
                        half_h = args.height / 2.0
                        # x axis = lon, y axis = lat
                        ulx = lon - half_w * pixel
                        uly = lat + half_h * pixel  # assuming lat increases northwards
                        # now produce tfw from direct params
                        tfw = parse_direct_params({
                            'pixel_size_x': pixel,
                            'pixel_size_y': pixel,
                            'upper_left_x': ulx,
                            'upper_left_y': uly
                        })
                        print("Using top-level lat/lng as image center with provided pixel-size and width/height")
                else:
                    # upper-left mode: lon/lat is the UL corner
                    ulx = lon
                    uly = lat
                    tfw = parse_direct_params({
                        'pixel_size_x': pixel,
                        'pixel_size_y': pixel,
                        'upper_left_x': ulx,
                        'upper_left_y': uly
                    })
                    print("Using top-level lat/lng as upper-left with provided pixel-size")
            else:
                # pixel-size not provided -> maybe user provided width/height and a bbox? but we already tried bbox
                pass

    # 5. bbox provided directly in JSON (list or dict)
    if tfw is None and 'bbox' in data:
        bb = data['bbox']
        if isinstance(bb, dict):
            try:
                bbox_list = [bb['xmin'], bb['ymin'], bb['xmax'], bb['ymax']]
            except Exception as e:
                bbox_list = None
            if bbox_list:
                w = data.get('width') or args.width
                h = data.get('height') or args.height
                if w is None or h is None:
                    print("bbox present but width/height missing. Provide --width/--height or include them in JSON.", file=sys.stderr)
                else:
                    try:
                        tfw = parse_bbox_with_size(bbox_list, int(w), int(h))
                        print("Using bbox from JSON")
                    except Exception as e:
                        print(f"Failed parse bbox(dict): {e}", file=sys.stderr)
        elif isinstance(bb, (list,tuple)) and len(bb) == 4:
            w = data.get('width') or args.width
            h = data.get('height') or args.height
            if w is None or h is None:
                print("bbox present but width/height missing. Provide --width/--height or include them in JSON.", file=sys.stderr)
            else:
                try:
                    tfw = parse_bbox_with_size(list(bb), int(w), int(h))
                    print("Using bbox list from JSON")
                except Exception as e:
                    print(f"Failed parse bbox(list): {e}", file=sys.stderr)

    if tfw is None:
        # cannot proceed
        print("\nERROR: 无法从 JSON 中解析出足够的地理参数来生成 tfw。可行做法（任选其一）：", file=sys.stderr)
        print("  1) 在 JSON 中加入 'geotransform': [GT0,GT1,GT2,GT3,GT4,GT5]，或 'pixel_size_x','pixel_size_y','upper_left_x','upper_left_y'.", file=sys.stderr)
        print("  2) 在 JSON 的 'data' 数组中填入有效点（每项含 latitude & longitude），并在运行时提供 --width 和 --height。脚本会用点云计算 bbox。", file=sys.stderr)
        print("  3) 如果 JSON 只有单个顶层 lat/lng（表示图像左上或中心），请提供 --pixel-size（像元分辨率）和必要的 --width/--height。", file=sys.stderr)
        print("\n示例：", file=sys.stderr)
        print("  python json2tfw.py -i my.json -o out.tfw --width 1024 --height 768", file=sys.stderr)
        print("  python json2tfw.py -i my.json -o out.tfw --coord-mode upper-left --pixel-size 0.0001 --width 1024 --height 768", file=sys.stderr)
        sys.exit(3)

    A,D,B,E,C,F = tfw
    try:
        write_tfw(outp, A, D, B, E, C, F)
        print(f"tfw 已写入: {outp}")
        print("tfw 内容（6 行）:")
        print(f"{A:.12f}")
        print(f"{D:.12f}")
        print(f"{B:.12f}")
        print(f"{E:.12f}")
        print(f"{C:.12f}")
        print(f"{F:.12f}")
    except Exception as e:
        print(f"写入 tfw 失败: {e}", file=sys.stderr)
        sys.exit(4)

if __name__ == "__main__":
    main()
