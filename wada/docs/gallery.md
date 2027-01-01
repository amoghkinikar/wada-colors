# Gallery of the named maps

This page shows the [named maps](heatmaps.md#named-maps) of wada on the same picture, so that you can compare the colors alone.
Use a map by its name: `plt.imshow(z, cmap="kelp")`, or `wada.heatmap(z, cmap="kelp")` for limits that suit the data.

## Maps with a dark start

![Twenty maps with a dark start on a grain of pollen](../../examples/pollen_1.webp)

*A pollen grain of a morning glory in an electron microscope. The maps are sorted by how dark they start.
Picture: [pollen of Ipomoea purpurea](https://commons.wikimedia.org/wiki/File:Ipomoea_purpurea_pollen.jpg), Electron Microscope Facility, Dartmouth College, public domain.*

## Maps with a lighter start

![Twenty more maps on the same grain of pollen, with a lighter start](../../examples/pollen_2.webp)

*The same grain. The maps continue from `estuary` to `opal`, which starts lightest. Picture: as above.*

## Two-sided and isoluminant maps

![Three two-sided maps and two isoluminant ones on spiral waves](../../examples/two_sided.webp)

*A signal that goes above and below zero. `jellyfish`, `kingfisher` and `artichoke` have two sides and are meant for data with a
[center](heatmaps.md#a-heatmap-that-suits-the-data). `kingfisher` and `artichoke` are a pair: with red-green color blindness
they look nearly alike. `lantana` and `lagoon` have one lightness throughout, so that they
[do not suit color-blind readers](colormaps.md#maps-that-change-only-in-hue). Data: our own simulation.*

## Maps for angles

![The five cyclic maps on spiral waves](../../examples/cyclic.webp)

*The phase of simulated spiral waves. Both ends of these maps have the same color, so that −180° and 180° look alike.
`ceedee` has one lightness throughout, which suits [phase together with amplitude](colormaps.md#phase-and-amplitude-together), but not
color-blind readers. Data: our own simulation.*

## Lightness

![The lightness of every named map from its low end to its high end](../../examples/lightness.webp)

*The lightness of each map from its low end, on the left, to its high end. 0 is black and 100 is white. Lightness rises throughout
in the one-way maps. It turns once in the two-sided and cyclic maps. It stays the same in the isoluminant ones and in the cyclic `ceedee`.
We calculated it in CAM16-UCS. The figure follows the one in
[matplotlib's guide to colormaps](https://matplotlib.org/stable/users/explain/colors/colormaps.html).*

## Other pictures

A map looks different on other pictures. The first column is in matplotlib's `gray`.

![Pollen, frost and clouds on Saturn, each in five maps](../../examples/photos_1.webp)

*(a–e) [Pollen of Helianthus annuus](https://commons.wikimedia.org/wiki/File:Helianthus_annuus_pollen_1.jpg), Electron Microscope Facility, Dartmouth College,
public domain. (f–j) [Frost](https://commons.wikimedia.org/wiki/File:-Frost-_MET_DP351924.jpg), Wilson Bentley, about 1910, The Metropolitan Museum of Art, [CC0](https://creativecommons.org/publicdomain/zero/1.0/).
(k–o) [North pole of Saturn](https://commons.wikimedia.org/wiki/File:Saturn_north_polar_hexagon_2012-11-27.jpg), Cassini, 27 November 2012,
NASA/JPL-Caltech/Space Science Institute, public domain.*

![Pollen, a crater on the Moon and graphene, each in five maps](../../examples/photos_2.webp)

*(a–e) [Pollen of Lilium auratum](https://commons.wikimedia.org/wiki/File:Lilium_auratum_-_pollen.jpg), Electron Microscope Facility, Dartmouth College, public
domain. (f–j) [The crater Tycho](https://commons.wikimedia.org/wiki/File:Ejecta_in_Tycho_crater_%28LROC253_-_tycho%29.png), Lunar Reconnaissance Orbiter Camera,
NASA/GSFC/Arizona State University, public domain. (k–o) [Carbon atoms in graphene](https://commons.wikimedia.org/wiki/File:Carbon_atoms_in_graphene.jpg), in an
atomic force microscope, by the Commons user AFM real, [CC0](https://creativecommons.org/publicdomain/zero/1.0/).*

We cut the pictures, made them smaller and replaced their greys by the colors of the maps. The
[list of sources](../../examples/data/README.md#pictures) says more about each one, and
[`examples/named_maps.py`](../../examples/named_maps.py) draws the figures.

## Photos behind the colors

Some maps took their colors from photos on Wikimedia Commons. We ordered the colors by lightness and smoothed them. The photos
themselves are not part of wada. We thank the people who shared them:

| Map | Photo | By | License |
|---|---|---|---|
| `azurite` | [2009 04 19 - 4749 - Washington DC - Natural History Museum - Malachite (3527562498)](https://commons.wikimedia.org/wiki/File:2009_04_19_-_4749_-_Washington_DC_-_Natural_History_Museum_-_Malachite_%283527562498%29.jpg) | thisisbossi | [CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0/) |
| `grove` | [Briant Park Summit NJ June 2012 sun through trees 8](https://commons.wikimedia.org/wiki/File:Briant_Park_Summit_NJ_June_2012_sun_through_trees_8.jpg) | Tomwsulcer | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| | [Backlit lime-green foliage framing a dark trunk, Potawatomi State Park, Wisconsin](https://commons.wikimedia.org/wiki/File:Backlit_lime-green_foliage_framing_a_dark_trunk,_Potawatomi_State_Park,_Wisconsin.jpg) | Z3lvs | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| | [-Autumn Colours- (31994303088)](https://commons.wikimedia.org/wiki/File:-Autumn_Colours-_%2831994303088%29.jpg) | Guido from Berlin | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| `kelp` | [Bosque de macroalgas submarino](https://commons.wikimedia.org/wiki/File:Bosque_de_macroalgas_submarino.jpg) | BravoGonzalo | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| | [Bosque de macroalgas gigantes (Macrocystis pyrifera)](https://commons.wikimedia.org/wiki/File:Bosque_de_macroalgas_gigantes_%28Macrocystis_pyrifera%29.jpg) | BravoGonzalo | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| | [Kelp forest Channel Islands](https://commons.wikimedia.org/wiki/File:Kelp_forest_Channel_Islands.JPG) | PatríciaR | [CC BY-SA 2.5](https://creativecommons.org/licenses/by-sa/2.5/) |
| `lichen` | [Diamond Craters 8 (6993604944)](https://commons.wikimedia.org/wiki/File:Diamond_Craters_8_%286993604944%29.jpg) | Bureau of Land Management | public domain |
| | [Map and rim lichen on red granite in Pinnevik 1](https://commons.wikimedia.org/wiki/File:Map_and_rim_lichen_on_red_granite_in_Pinnevik_1.jpg) | W.carter | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| | [Landkartenflechte (Rhizocarpon geographicum) Biosphärenpark Nockberge, Kärnten](https://commons.wikimedia.org/wiki/File:Landkartenflechte_%28Rhizocarpon_geographicum%29_Biosph%C3%A4renpark_Nockberge,_K%C3%A4rnten.jpg) | Naturpuur | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| | [Cladonia stellaris in pine forest - Almunge, Uppsala country, SE](https://commons.wikimedia.org/wiki/File:Cladonia_stellaris_in_pine_forest_-_Almunge,_Uppsala_country,_SE.jpg) | Yaros.cv | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| `malmaison` | [Rosa 'Souvenir de la Malmaison' 1](https://commons.wikimedia.org/wiki/File:Rosa_%27Souvenir_de_la_Malmaison%27_1.jpg) | Nadiatalent | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `mammatus` | [Bluemamatus](https://commons.wikimedia.org/wiki/File:Bluemamatus.jpg) | not named | public domain |
| `nacreous` | [Nacreous clouds 33](https://commons.wikimedia.org/wiki/File:Nacreous_clouds_33.jpg) | Robpol33 | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `orbit` | [ISS-36 Sunset over the Aleutian Islands with noctilucent clouds](https://commons.wikimedia.org/wiki/File:ISS-36_Sunset_over_the_Aleutian_Islands_with_noctilucent_clouds.jpg) | NASA | public domain |
| `passionfruit` | [@dailyshoot- 2010-05-24- Today's color is purple](https://commons.wikimedia.org/wiki/File:@dailyshoot-_2010-05-24-_Today%27s_color_is_purple._Maybe_you%27ll_find_it_on_a_fruit._Maybe_a_flower._Or,_maybe_a_sign._Make_a_photo_and_post_it._-ds190_%284637933426%29.jpg) | cogdogblog | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |
| | [A newly opened iris, yet another color of this year's amazing palette](https://commons.wikimedia.org/wiki/File:A_newly_opened_iris,_yet_another_color_of_this_year%27s_amazing_palette._%2817440137959%29.jpg) | cogdogblog | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `pearl` | [Alkonyati gyöngyházfényű felhők](https://commons.wikimedia.org/wiki/File:Alkonyati_gy%C3%B6ngyh%C3%A1zf%C3%A9ny%C5%B1_felh%C5%91k.jpg) | not named | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `reef` | [Grosse Roche Beach in Saint-Marc, Haiti](https://commons.wikimedia.org/wiki/File:Grosse_Roche_Beach_in_Saint-Marc,_Haiti.jpg) | Didier Moïse | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| `tulip` | [Awesome tulip (44674196735)](https://commons.wikimedia.org/wiki/File:Awesome_tulip_%2844674196735%29.jpg) | bluesbby | [CC BY 2.0](https://creativecommons.org/licenses/by/2.0/) |

`wada.maps["kelp"].source` says how each map was made.
