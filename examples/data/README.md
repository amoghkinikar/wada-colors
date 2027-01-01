# Data of the examples

## Ocean

`drifters.npz` holds yearly mean values of sea surface temperature and of the speed of surface currents, measured by drifting
buoys of the NOAA Global Drifter Program.

- **Source:** Global Drifter Program, Climatology, Annual Means, version 3.10, NOAA/AOML and University of Miami, from the
  [ERDDAP server of AOML](https://erddap.aoml.noaa.gov/gdp/erddap/info/drifter_annualmeans/index.html). Downloaded on
  29 December 2026.
- **Please cite:** L. C. Laurindo, A. J. Mariano and R. Lumpkin (2017), "An improved near-surface velocity climatology for the
  global ocean from drifter observations", Deep-Sea Research Part I 124, 73–92,
  [doi:10.1016/j.dsr.2017.04.009](https://doi.org/10.1016/j.dsr.2017.04.009).
- **License:** [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
- **Changes:** we took every second grid point, so the grid has steps of half a degree. We computed the speed from the two
  velocities.
- **Units:** `speed` is in tenths of a cm/s and `temperature` in hundredths of a °C. The value -32768 means that there is no data.

## Pictures

The grey pictures in `photos/` come from Wikimedia Commons, downloaded on 29 December 2026. We cut them, made them smaller and
stored them in grey.

| File | Picture | By | Original | Terms |
|---|---|---|---|---|
| `morning_glory.png` | [Pollen of *Ipomoea purpurea*](https://commons.wikimedia.org/wiki/File:Ipomoea_purpurea_pollen.jpg), scanning electron microscope | Electron Microscope Facility, Dartmouth College (contact: Louisa Howard) | [archived page](https://web.archive.org/web/20070327003939/http://remf.dartmouth.edu/images/botanicalPollenSEM/image/04convolvulaceaepollen.jpg) | public domain |
| `sunflower.png` | [Pollen of *Helianthus annuus*](https://commons.wikimedia.org/wiki/File:Helianthus_annuus_pollen_1.jpg), scanning electron microscope | Electron Microscope Facility, Dartmouth College (contact: Louisa Howard) | [archived page](https://web.archive.org/web/20051219073844/http://remf.dartmouth.edu/images/botanicalPollenSEM/image/11asteraceae%28helian.%29pollen.jpg) | public domain |
| `lily.png` | [Pollen of *Lilium auratum*](https://commons.wikimedia.org/wiki/File:Lilium_auratum_-_pollen.jpg), back-scattered electrons | Electron Microscope Facility, Dartmouth College (contact: Louisa Howard) | [archived page](https://web.archive.org/web/20041216214625/http://remf.dartmouth.edu/images/botanicalPollenSEM/source/3.html) | public domain |
| `frost.png` | [Frost](https://commons.wikimedia.org/wiki/File:-Frost-_MET_DP351924.jpg), gelatin silver print, about 1910 | Wilson Alwyn Bentley (1865–1931) | [The Metropolitan Museum of Art](https://www.metmuseum.org/art/collection/search/669362), 2015.201, Purchase, Alfred Stieglitz Society Gifts, 2015 | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `saturn.png` | [North pole of Saturn](https://commons.wikimedia.org/wiki/File:Saturn_north_polar_hexagon_2012-11-27.jpg), Cassini, 27 November 2012, not calibrated | NASA/JPL-Caltech/Space Science Institute; cropped and cleaned by the Commons user WolfmanSF | CICLOPS, "Saturn Rev 175 Raw Preview 3" (no longer online) | public domain |
| `tycho.png` | [The crater Tycho](https://commons.wikimedia.org/wiki/File:Ejecta_in_Tycho_crater_%28LROC253_-_tycho%29.png), Lunar Reconnaissance Orbiter Camera | NASA/GSFC/Arizona State University | [LROC, "Ejecta in Tycho crater"](https://www.lroc.asu.edu/posts/253) | public domain |
| `graphene.png` | [Carbon atoms in graphene](https://commons.wikimedia.org/wiki/File:Carbon_atoms_in_graphene.jpg), atomic force microscope in air, 2 November 2026 | the Commons user AFM real | made by this user, according to the Commons page | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |

Two photos in color, made smaller, show how a map comes from a photo:

| File | Picture | By | Terms |
|---|---|---|---|
| `iris.jpg` | [A newly opened iris](https://commons.wikimedia.org/wiki/File:A_newly_opened_iris,_yet_another_color_of_this_year%27s_amazing_palette._(17440137959).jpg) | cogdogblog | [CC0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `hot_spring.jpg` | [Grand Prismatic Spring](https://commons.wikimedia.org/wiki/File:Grand_prismatic_spring.jpg) | Jim Peaco, National Park Service | public domain |

These organizations and people did not take part in wada and do not endorse it.

## Sky

`sky/m51_xray.jpg` and `sky/m51_visible.jpg` show the galaxy M51 in X-rays, from the Chandra X-ray Observatory, and in visible light, from
the Hubble Space Telescope (ACS/WFC, filters F658N and F814W).

- **Source:** the files `m51_xray.fits` and `m51_optical_R.fits` of
  [openFITS](https://chandra.si.edu/photo/openFITS/multiwavelength_data.html), Chandra X-ray Center, downloaded on 29 December 2026.
- **Credit:** X-ray: NASA/CXC/Wesleyan Univ./R.Kilgard, et al; Optical: NASA/STScI.
- **Terms:** the [Chandra image policy](https://chandra.si.edu/photo/image_use.html) claims no copyright on Chandra content and asks for
  credit.
- **Changes:** we averaged blocks of 4 × 4 pixels and stored the result as JPEG with 256 levels. The files were prepared for making
  pictures, so the numbers are not measured brightness.

NASA and the other institutions did not take part in wada and do not endorse it.

## Reef and spiral waves

- `reef.npz` holds the height of the sea floor near Lizard Island in meters, 145.25–145.9° E and 14.35–15.05° S, from the
  [GMRT synthesis](https://www.gmrt.org), license [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We took every third
  grid point and rounded to whole meters. Please cite W. B. F. Ryan et al. (2009), "Global Multi-Resolution Topography
  synthesis", Geochemistry, Geophysics, Geosystems 10(3), [doi:10.1029/2008GC002332](https://doi.org/10.1029/2008GC002332).
- `spirals.npz` holds the phase of simulated spiral waves (complex Ginzburg–Landau equation) in degrees. We made it for wada.
