from __future__ import annotations

import argparse
from pathlib import Path
import random
import re

from PIL import Image, ImageDraw, ImageFont


HEX_COLOR_PATTERN = re.compile(r"^#?[0-9a-fA-F]{6}$")


def measure_text(
	draw: ImageDraw.ImageDraw,
	text: str,
	font: ImageFont.FreeTypeFont,
) -> tuple[int, int, tuple[int, int, int, int]]:
	bbox = draw.textbbox((0, 0), text, font=font)
	text_width = bbox[2] - bbox[0]
	text_height = bbox[3] - bbox[1]
	return text_width, text_height, bbox


def find_max_font_size(
	draw: ImageDraw.ImageDraw,
	text: str,
	font_path: Path,
	min_size: int,
	max_size: int,
	max_width: int,
	max_height: int,
) -> int:
	best_size = min_size
	low = min_size
	high = max_size

	while low <= high:
		mid = (low + high) // 2
		font = ImageFont.truetype(str(font_path), mid)
		text_width, text_height, _ = measure_text(draw, text, font)

		if text_width <= max_width and text_height <= max_height:
			best_size = mid
			low = mid + 1
		else:
			high = mid - 1

	return best_size


def get_draw_area(
	image_width: int,
	image_height: int,
	auto_margin_ratio: float,
	margin_ratios: tuple[float, float, float, float] | None,
	start_x: int | None,
	start_y: int | None,
	end_x: int | None,
	end_y: int | None,
) -> tuple[int, int, int, int]:
	if all(value is None for value in (start_x, start_y, end_x, end_y)):
		if margin_ratios is None:
			top_ratio = right_ratio = bottom_ratio = left_ratio = auto_margin_ratio
		else:
			top_ratio, right_ratio, bottom_ratio, left_ratio = margin_ratios

		left_margin = int(image_width * left_ratio)
		right_margin = int(image_width * right_ratio)
		top_margin = int(image_height * top_ratio)
		bottom_margin = int(image_height * bottom_ratio)

		auto_start_x = left_margin
		auto_start_y = top_margin
		auto_end_x = max(auto_start_x + 1, image_width - right_margin)
		auto_end_y = max(auto_start_y + 1, image_height - bottom_margin)
		return auto_start_x, auto_start_y, auto_end_x, auto_end_y

	if any(value is None for value in (start_x, start_y, end_x, end_y)):
		raise ValueError(
			"開始位置と終端位置を指定する場合は --start-x --start-y --end-x --end-y をすべて指定してください。"
		)

	assert start_x is not None and start_y is not None and end_x is not None and end_y is not None

	if start_x < 0 or start_y < 0:
		raise ValueError("開始位置は0以上で指定してください。")
	if end_x <= start_x or end_y <= start_y:
		raise ValueError("終端位置は開始位置より大きく指定してください。")
	if end_x > image_width or end_y > image_height:
		raise ValueError(
			f"指定範囲が画像サイズを超えています: image=({image_width},{image_height}) area=({start_x},{start_y})-({end_x},{end_y}) image_size=({image_width},{image_height})"
		)

	return start_x, start_y, end_x, end_y


def draw_text_on_button(
	image_path: Path,
	output_path: Path,
	text: str,
	font_path: Path,
	resolved_size: int,
	text_color: str,
	auto_margin_ratio: float,
	margin_ratios: tuple[float, float, float, float] | None,
	start_x: int | None,
	start_y: int | None,
	end_x: int | None,
	end_y: int | None,
) -> None:
	with Image.open(image_path).convert("RGBA") as image:
		draw = ImageDraw.Draw(image)

		draw_start_x, draw_start_y, draw_end_x, draw_end_y = get_draw_area(
			image_width=image.width,
			image_height=image.height,
			auto_margin_ratio=auto_margin_ratio,
			margin_ratios=margin_ratios,
			start_x=start_x,
			start_y=start_y,
			end_x=end_x,
			end_y=end_y,
		)

		area_width = draw_end_x - draw_start_x
		area_height = draw_end_y - draw_start_y
		if area_width <= 0 or area_height <= 0:
			raise ValueError("描画範囲が不正です。余白・座標指定を見直してください。")

		font = ImageFont.truetype(str(font_path), resolved_size)
		text_width, text_height, bbox = measure_text(draw, text, font)

		x = draw_start_x + (area_width - text_width) // 2 - bbox[0]
		y = draw_start_y + (area_height - text_height) // 2 - bbox[1]

		draw.text((x, y), text, font=font, fill=text_color)

		output_path.parent.mkdir(parents=True, exist_ok=True)
		image.save(output_path)


def find_common_font_size(
	image_paths: list[Path],
	text: str,
	font_path: Path,
	min_font_size: int,
	max_font_size: int,
	auto_margin_ratio: float,
	margin_ratios: tuple[float, float, float, float] | None,
	start_x: int | None,
	start_y: int | None,
	end_x: int | None,
	end_y: int | None,
) -> int:
	if max_font_size < min_font_size:
		raise ValueError("--max-font-size は --min-font-size 以上で指定してください。")

	common_size = max_font_size

	for image_path in image_paths:
		with Image.open(image_path).convert("RGBA") as image:
			draw = ImageDraw.Draw(image)
			draw_start_x, draw_start_y, draw_end_x, draw_end_y = get_draw_area(
				image_width=image.width,
				image_height=image.height,
				auto_margin_ratio=auto_margin_ratio,
				margin_ratios=margin_ratios,
				start_x=start_x,
				start_y=start_y,
				end_x=end_x,
				end_y=end_y,
			)

			area_width = draw_end_x - draw_start_x
			area_height = draw_end_y - draw_start_y
			if area_width <= 0 or area_height <= 0:
				raise ValueError("描画範囲が不正です。余白・座標指定を見直してください。")

			max_size_for_image = find_max_font_size(
				draw=draw,
				text=text,
				font_path=font_path,
				min_size=min_font_size,
				max_size=max_font_size,
				max_width=area_width,
				max_height=area_height,
			)
			common_size = min(common_size, max_size_for_image)

	return common_size


def parse_margin(value: str) -> tuple[float, float, float, float]:
	numbers = [item for item in re.split(r"[\s,()]+", value) if item]
	if len(numbers) != 4:
		raise argparse.ArgumentTypeError(
			"--margin は top,right,bottom,left の4要素で指定してください。例: --margin 0.1,0.2,0.2,0.2"
		)

	try:
		top, right, bottom, left = (float(item) for item in numbers)
	except ValueError as error:
		raise argparse.ArgumentTypeError("--margin は数値で指定してください。") from error

	for margin in (top, right, bottom, left):
		if not 0 <= margin < 1:
			raise argparse.ArgumentTypeError("--margin の各値は 0以上1未満で指定してください。")

	if top + bottom >= 1 or left + right >= 1:
		raise argparse.ArgumentTypeError(
			"--margin は上下合計・左右合計が1未満になるように指定してください。"
		)

	return top, right, bottom, left


def parse_text_color(value: str) -> str:
	if value.lower() == "random":
		return "random"

	if not HEX_COLOR_PATTERN.fullmatch(value):
		raise argparse.ArgumentTypeError(
			"--text-color は RRGGBB または #RRGGBB 形式（例: 00ff00, #000000）または random を指定してください。"
		)

	return f"#{value.lstrip('#')}"


def resolve_text_color(text_color: str) -> str:
	if text_color == "random":
		return f"#{random.randint(0, 0xFFFFFF):06x}"
	return text_color


def parse_args() -> argparse.Namespace:
	parser = argparse.ArgumentParser(
		description="material配下のボタン画像へ文字を描画して保存します。"
	)
	parser.add_argument(
		"--input-dir",
		type=Path,
		required=True,
		help="入力画像ディレクトリ",
	)
	parser.add_argument(
		"--output-dir",
		type=Path,
		default=Path("output_buttons"),
		help="出力画像ディレクトリ",
	)
	parser.add_argument(
		"--font-path",
		type=Path,
		default=Path("DotGothic16-Regular.ttf"),
		help="使用するフォントファイル",
	)
	parser.add_argument(
		"--text",
		default="テスト",
		help="描画する文字列（デフォルト: テスト）",
	)
	parser.add_argument(
		"--font-size",
		type=int,
		default=28,
		help="フォントサイズ（範囲指定なしのときに使用）",
	)
	parser.add_argument(
		"--min-font-size",
		type=int,
		default=8,
		help="範囲内へ自動調整するときの最小フォントサイズ",
	)
	parser.add_argument(
		"--max-font-size",
		type=int,
		default=128,
		help="範囲内へ自動調整するときの最大フォントサイズ",
	)
	parser.add_argument(
		"--text-color",
		type=parse_text_color,
		default="#333333",
		help="文字色（RRGGBB または #RRGGBB）または random。例: --text-color 00ff00 / --text-color #000000 / --text-color random",
	)
	parser.add_argument(
		"--auto-margin-ratio",
		type=float,
		default=0.2,
		help="位置未指定時の自動余白率（画像サイズに対する比率。デフォルト: 0.2）",
	)
	parser.add_argument(
		"--margin",
		type=parse_margin,
		default=None,
		help="位置未指定時の余白率(top,right,bottom,left)。例: --margin 0.1,0.2,0.2,0.2",
	)
	parser.add_argument("--start-x", type=int, default=None, help="描画範囲の開始X座標(px)")
	parser.add_argument("--start-y", type=int, default=None, help="描画範囲の開始Y座標(px)")
	parser.add_argument("--end-x", type=int, default=None, help="描画範囲の終端X座標(px)")
	parser.add_argument("--end-y", type=int, default=None, help="描画範囲の終端Y座標(px)")
	parser.add_argument(
		"--exclude-dir",
		action="append",
		default=[],
		help="除外するフォルダ（input-dirからの相対パス）。複数指定可。例: --exclude-dir 03 --exclude-dir 01/sub",
	)
	return parser.parse_args()


def is_excluded(relative_path: Path, excluded_dirs: list[Path]) -> bool:
	for excluded_dir in excluded_dirs:
		if excluded_dir in relative_path.parents:
			return True
	return False


def main() -> None:
	args = parse_args()

	if not args.input_dir.exists():
		raise FileNotFoundError(f"入力ディレクトリが見つかりません: {args.input_dir}")
	if not args.font_path.exists():
		raise FileNotFoundError(f"フォントが見つかりません: {args.font_path}")
	if not 0 <= args.auto_margin_ratio < 0.5:
		raise ValueError("--auto-margin-ratio は 0以上0.5未満で指定してください。")

	excluded_dirs = [Path(path) for path in args.exclude_dir]
	image_paths = sorted(args.input_dir.rglob("*.png"))
	image_paths = [
		image_path
		for image_path in image_paths
		if not is_excluded(image_path.relative_to(args.input_dir), excluded_dirs)
	]
	if not image_paths:
		raise FileNotFoundError(f"PNG画像が見つかりません: {args.input_dir}")

	resolved_size = find_common_font_size(
		image_paths=image_paths,
		text=args.text,
		font_path=args.font_path,
		min_font_size=args.min_font_size,
		max_font_size=args.max_font_size,
		auto_margin_ratio=args.auto_margin_ratio,
		margin_ratios=args.margin,
		start_x=args.start_x,
		start_y=args.start_y,
		end_x=args.end_x,
		end_y=args.end_y,
	)

	for image_path in image_paths:
		relative_path = image_path.relative_to(args.input_dir)
		output_path = args.output_dir / relative_path
		resolved_color = resolve_text_color(args.text_color)
		draw_text_on_button(
			image_path=image_path,
			output_path=output_path,
			text=args.text,
			font_path=args.font_path,
			resolved_size=resolved_size,
			text_color=resolved_color,
			auto_margin_ratio=args.auto_margin_ratio,
			margin_ratios=args.margin,
			start_x=args.start_x,
			start_y=args.start_y,
			end_x=args.end_x,
			end_y=args.end_y,
		)

	print(f"{len(image_paths)}件の画像へ '{args.text}' を描画しました。")
	print(f"出力先: {args.output_dir}")


if __name__ == "__main__":
	main()
