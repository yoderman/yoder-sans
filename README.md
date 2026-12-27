# Yoder Sans

A clear, slightly narrow sans-serif for car head units and other screens read at a glance. Two widths, ten styles.

![Specimen](images/specimen.png)

| Width | Styles |
|---|---|
| Yoder Sans | Regular, Oblique, Medium, Strong, Strong Oblique |
| Yoder Sans Narrow | Regular, Oblique, Medium, Strong, Strong Oblique |

Strong is the bold style (weight 700) and Oblique fills the italic slot. Use the normal width for titles and clocks, and Narrow for list rows and body text. Numbers are all the same width, so clocks don't shift.

Covers English and common Western European accents.

## Install

Download the zip from the latest release, or take the TTFs from `fonts/ttf`.

## Build

Run from the `sources` folder:

    pip install fonttools skia-pathops shapely numpy
    python build.py

## License

SIL Open Font License 1.1; see [OFL.txt](OFL.txt). Yoder Sans is a modified version of Noto Sans, copyright The Noto Project Authors. It is an independent project, not affiliated with or endorsed by Google or any car maker.
