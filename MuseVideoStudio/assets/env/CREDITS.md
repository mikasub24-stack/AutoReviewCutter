# Nguồn tài nguyên nền (assets/env, assets/humans)

Tất cả đều là CC0 (phạm vi công cộng), dùng thương mại được, không bắt buộc ghi nguồn. Ghi lại ở đây để truy được gốc.

## Poly Haven (https://polyhaven.com, CC0)
- Texture PBR: brown_mud_02, forest_ground_04, leafy_grass, mud_forest, dry_ground_01, red_laterite_soil_stones,
  burned_ground_01, coast_sand_01, excavated_soil_wall, weathered_planks, wood_plank_wall, fabric_pattern_05,
  fabric_pattern_07, bark_brown_02, pine_bark, broken_brick_wall, castle_brick_broken_06, stone_wall_03,
  concrete_wall_008, rusty_metal_02, green_metal_rust, rock_boulder_cracked
- HDRI bầu trời: kloofendal_48d_partly_cloudy_puresky, kloofendal_misty_morning_puresky, belfast_sunset_puresky,
  moonlit_golf, kloofendal_overcast_puresky, kloofendal_28d_misty_puresky
- Mô hình 3D: bolt_action_rifle_7_62, ammo_box, barrel_03, old_military_crate, wooden_military_crate,
  metal_jerrycan_green, rock_07, rock_09, dead_tree_trunk, fern_02, grass_medium_01, grass_medium_02, kite_shield,
  cannon_01, dutch_ship_medium, portable_searchlight, shrub_02, tree_stump_01, barrel_stove, vintage_oil_lamp

## MakeHuman / MPFB (https://static.makehumancommunity.org, CC0)
- Gói system assets, skins, hats (mũ sắt M1, mũ Corinthian, mũ Templar), shirts, pants, bodyparts (râu), equipment.
- Mười nhân vật h01..h10 dựng từ các gói trên bằng tools/humans/build_characters.py.

## Chuyển động
- assets/humans/clips.json là dữ liệu chuyển động tự tính lại (độ lệch xoay từng xương theo từng khung hình)
  từ bộ clip Mixamo "Pro Rifle Pack". Không chứa file Mixamo gốc và không chứa nhân vật Mixamo.

## Pixabay (https://pixabay.com, Pixabay Content License — dùng thương mại được, không bắt buộc ghi nguồn)
- assets/env/fx/fire_luma.mp4: cắt khung hình, lấy độ sáng (đen trắng) và giảm cỡ từ clip «Lửa, Ngọn lửa, Sự cháy, Cháy, Nhiều màu» (video số 211002, 10 giây); trong phim được đổi sang màu lửa. Nên đọc lại trang giấy phép Pixabay trước khi phát hành rộng.
