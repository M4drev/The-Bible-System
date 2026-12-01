"""Cartela de reflexão e transições locais para os cortes."""
from PIL import Image, ImageDraw, ImageFont
from .clip_design import FONTS, INK, BLUE, editorial_background, fitted_text

DURATION = 4.8
TRANSITIONS = ('dissolve', 'slide', 'wipe', 'recede')
PHRASES = (
    'Não adianta assistir a diversos conteúdos sem pôr em prática o que você aprende.',
    'Vale mais refletir sobre um ensinamento e vivê-lo do que assistir a muitos vídeos e continuar do mesmo jeito.',
    'Antes de buscar mais conteúdo, escolha um ensinamento deste vídeo e coloque-o em prática.',
)
VERSES = (
    ('“sede praticantes da palavra, e não somente ouvintes”', 'Tiago 1:22 · BLIVRE'),
)


def validate(selection):
    if (not isinstance(selection, dict) or selection.get('transition') not in TRANSITIONS
            or type(selection.get('phrase')) is not int or not 0 <= selection['phrase'] < len(PHRASES)
            or type(selection.get('verse')) is not int or not 0 <= selection['verse'] < len(VERSES)):
        raise ValueError('Escolha um encerramento válido.')
    return selection


def card(selection, time=DURATION):
    validate(selection)
    image = editorial_background()
    draw = ImageDraw.Draw(image)
    mono = ImageFont.truetype(FONTS / 'IBMPlexMono-Regular.ttf', 22)
    draw.text((75, 135), 'Antes do próximo vídeo', font=mono, fill=BLUE)
    font, lines, spacing = fitted_text(PHRASES[selection['phrase']], 564, 380, 49)
    for index, line in enumerate(lines):
        draw.text((75, 335 + index * spacing), line, font=font, fill=INK, anchor='lt')
    quote, citation = VERSES[selection['verse']]
    draw.line((75, 820, 645, 820), fill='#424e61')
    font, lines, spacing = fitted_text(quote, 540, 180, 36)
    for index, line in enumerate(lines):
        draw.text((90, 854 + index * spacing), line, font=font, fill=INK, anchor='lt')
    quote_bottom = draw.textbbox((90, 854 + (len(lines) - 1) * spacing), lines[-1], font=font, anchor='lt')[3]
    draw.text((90, quote_bottom + 24), citation, font=mono, fill=BLUE, anchor='lt')
    # O texto permanece inteiro desde o início. Só o desenho superior se forma.
    p = min(1, max(0, time / .7))
    paths = {
        'dissolve': [(485, 210), (535, 210), (535, 245), (585, 245)],
        'slide': [(465, 225), (520, 225), (535, 210), (550, 225), (535, 240), (520, 225), (605, 225)],
        'wipe': [(465, 250), (500, 250), (500, 230), (540, 230), (540, 210), (585, 210)],
        'recede': [(465, 250), (605, 250), (580, 250), (580, 215), (535, 185), (490, 215), (490, 250)],
    }
    points = paths[selection['transition']]
    for index, (start, end) in enumerate(zip(points, points[1:])):
        fraction = min(1, max(0, p * (len(points) - 1) - index))
        if fraction:
            draw.line((start, tuple(round(a + (b - a) * fraction) for a, b in zip(start, end))), fill='#a4b9ff', width=2)
    return image


def transition_frame(selection, last, time):
    image = card(selection, time)
    p = min(1, max(0, time / .36))
    if p == 1:
        return image
    layer = last.convert('RGBA')
    layer.putalpha(round(255 * .24 * (1 - p)))
    kind = selection['transition']
    if kind == 'slide':
        image.paste(layer, (-round(58 * p), 0), layer)
    elif kind == 'wipe':
        top = round(1280 * p)
        image.paste(layer.crop((0, top, 720, 1280)), (0, top), layer.crop((0, top, 720, 1280)))
        ImageDraw.Draw(image).line((56, top, 664, top), fill='#829fff', width=1)
    elif kind == 'recede':
        width, height = round(720 * (1 - .16 * p)), round(1280 * (1 - .16 * p))
        layer = layer.resize((width, height), Image.Resampling.LANCZOS)
        image.paste(layer, ((720 - width) // 2, (1280 - height) // 2), layer)
    else:
        image.paste(layer, (0, 0), layer)
    return image
