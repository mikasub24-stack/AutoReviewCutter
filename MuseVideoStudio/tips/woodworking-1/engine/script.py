"""Narration script (English).

Each tip is a list of beats: (key, step label or None, [spoken lines]).
The scene code times every action to the length of its beat.
"""

HOOK = [
    ("h1", "Ten woodworking tricks that make your work look like a pro built it."),
    ("h2", "No fancy tools. Just a pen, a saw, and a few smart ideas."),
    ("h3", "And stick around for number ten. It bends solid wood around a corner."),
]

OUTRO = [
    ("z1", "That's ten little tricks that save wood, time, and a lot of frustration."),
    ("z2", "Save this for your next project, and tell me which one you'll try first."),
]

TIPS = [
    {
        "n": 1, "title": "Trim around a boxed pipe",
        "tools": ["Trim strip", "Set square", "Pen", "Fine saw", "Glue + pins"],
        "beats": [
            ("intro", None, ["Trick number one. Your trim runs straight into a boxed-in pipe on the wall.",
                             "Here's how to go around it with four cuts, and no offcuts."]),
            ("measure", "Measure the box", ["Step one, measure the box. How wide it is, and how far it rises above your trim.",
                                            "Here it's twenty centimeters wide, and rises eight."]),
            ("math", "Work out the lengths", ["Each side piece is the rise plus the trim's width. Eight plus eight, so sixteen.",
                                              "The middle piece is twenty along its short edge, the same as the box."]),
            ("mark", "Mark four 45° cuts", ["Step two. Along one edge of the strip, tick off sixteen, twenty, and sixteen.",
                                            "Add the width of your saw blade at every cut.",
                                            "Then draw forty-five degree lines. The first two lean one way, the last two the other."]),
            ("cut", "Cut every line", ["Step three, saw each line with a fine-toothed saw. Keep the blade upright, and let it do the work."]),
            ("swap", "Swap pieces 2 and 4", ["Step four. Swap pieces two and four.",
                                             "Then dry fit them around the box, before any glue."]),
            ("fix", "Glue and pin", ["Step five, run a bead of glue on the back, press each piece home, and pin it."]),
            ("result", None, ["Look at that. The inlay lines run all the way around, with tight miters.",
                              "Why does it work? Every forty-five degree cut makes two matching faces, so one cut serves two pieces."]),
        ],
    },
    {
        "n": 2, "title": "Any corner, no protractor",
        "tools": ["Two trim strips", "Pen", "Set square", "Fine saw", "Glue + pins"],
        "beats": [
            ("intro", None, ["Trick number two. This corner isn't ninety degrees, like the slope under a staircase.",
                             "You don't need a protractor, or any math."]),
            ("lay1", "First strip past the corner", ["Step one, lay the first strip along the flat edge, and let it run past the corner."]),
            ("lay2", "Second strip on top", ["Step two, lay the second strip along the slope, right on top of the first."]),
            ("dots", "Mark where the edges cross", ["Step three, mark the two points where their edges cross. One inside, one outside."]),
            ("join", "Join the dots", ["Step four, lift them apart, and join the two marks on each strip."]),
            ("x", "X on the waste", ["Now put a big X on the ends you'll throw away, so you never cut on the wrong side."]),
            ("cut", "Cut on the waste side", ["Step five, saw on the waste side of each line, right up against it."]),
            ("fit", "Dry fit, glue, pin", ["Step six, dry fit the two pieces. Then glue and pin them."]),
            ("result", None, ["A tight joint, with the inlays meeting dead center, whatever the angle.",
                              "It works because both strips are the same width, so their edges cross right on the middle line of the corner."]),
        ],
    },
    {
        "n": 3, "title": "Fit a board to a wavy wall",
        "tools": ["Board", "Big washer", "Pen", "Jigsaw"],
        "beats": [
            ("intro", None, ["Trick number three. This shelf has to sit tight against a wall that is anything but straight.",
                             "Push a straight edge against it, and you get ugly gaps."]),
            ("touch", "Touch the biggest bump", ["Step one, push the board in until it touches the biggest bump, and keep it parallel to the wall."]),
            ("gap", "Check the widest gap", ["Step two, check the widest gap. Here it's about one and a half centimeters."]),
            ("washer", "Pick a washer", ["Step three, grab a washer that measures more than that gap from its center to its edge."]),
            ("trace", "Roll and trace", ["Step four, put your pen in the hole, and roll the washer along the wall, from one end to the other.",
                                         "The washer copies every bump straight onto your board."]),
            ("x", "X on the waste", ["Cross out the strip between the line and the wall. That part gets thrown away."]),
            ("cut", "Cut the wavy line", ["Step five, cut along the line with a jigsaw, keeping the blade on the waste side."]),
            ("push", "Slide it home", ["Step six, slide the board straight toward the wall."]),
            ("result", None, ["It hugs the wall from one end to the other.",
                              "This is called scribing. It works on shelves, countertops, and skirting boards."]),
        ],
    },
    {
        "n": 4, "title": "Find the center of a circle",
        "tools": ["Set square", "Pen", "Drill", "Screw"],
        "beats": [
            ("intro", None, ["Trick number four. You need the exact center of a round tabletop.",
                             "Guessing never works. But a two thousand year old bit of geometry does."]),
            ("corner", "Square corner on the rim", ["Step one, put the corner of anything square right on the rim. A set square, or even a sheet of paper."]),
            ("marks", "Mark both sides", ["Step two, mark where its two sides cross the edge."]),
            ("join", "Join the marks", ["Step three, join those two marks. That line always passes through the center."]),
            ("again", "Repeat elsewhere", ["Step four, turn the square to another spot, and do it all again."]),
            ("cross", None, ["Where the two lines cross is the center. Dead on."]),
            ("spin", "Screw and spin", ["Step five, drill a pilot hole, drive a screw, and give it a spin.",
                                        "See how the rim stays in place? That's a true center."]),
        ],
    },
    {
        "n": 5, "title": "Perfectly even wall slats",
        "tools": ["Slats", "Tape", "Pen", "Set square", "Glue + pins"],
        "beats": [
            ("intro", None, ["Trick number five. Spacing wall slats by eye almost never works. One gap always looks off."]),
            ("cut", "Cut slats to length", ["Step one, cut all your slats to length. Cross out the leftover end, and set it aside."]),
            ("ends", "Fix the first and last", ["Step two, fix the first and last slats flush with each end of the wall."]),
            ("tape", "Angle the tape", ["Step three, stretch your tape from the left edge of the first slat to the left edge of the last.",
                                        "Angle it until the reading divides easily. Here, seventy centimeters."]),
            ("ticks", "Mark every 14 cm", ["Step four. Six slats means five spaces, so make a mark every fourteen centimeters."]),
            ("plumb", "Draw plumb lines", ["Step five, draw a straight line down through each mark."]),
            ("place", "Set left edges on lines", ["Step six, set each slat with its left edge on a line, then glue and pin it."]),
            ("result", None, ["Every gap is identical, without any hard math.",
                              "It works because each slat, plus the gap beside it, makes one equal step."]),
        ],
    },
    {
        "n": 6, "title": "Square any corner with 3-4-5",
        "tools": ["Tape", "Pen", "Clamps", "Glue"],
        "beats": [
            ("intro", None, ["Trick number six. Gluing a big frame? Make sure the corner is truly square before the glue sets.",
                             "Your eye can't spot a few degrees, but the finished frame will."]),
            ("glue", "Glue the joint", ["Step one, run a bead of glue on the end of the side, and push it into the corner."]),
            ("m30", "Mark 30 cm", ["Step two, measure thirty centimeters along one side from the corner, and make a mark."]),
            ("m40", "Mark 40 cm", ["Step three, measure forty centimeters along the other side, and mark that too."]),
            ("diag", "Measure across", ["Step four, measure straight between the two marks.",
                                        "This one reads almost fifty-three, so the corner is too open. Less than fifty would mean it's too tight."]),
            ("adjust", "Nudge until it reads 50", ["Step five, tap the side in gently, until the tape reads exactly fifty."]),
            ("clamp", "Clamp and check again", ["Step six, clamp it, and check once more before the glue sets."]),
            ("result", None, ["Three, four, five is always a right angle. For bigger jobs, use sixty, eighty, and a hundred."]),
        ],
    },
    {
        "n": 7, "title": "Draw a perfect oval",
        "tools": ["Board", "Two nails", "String", "Pen", "Jigsaw", "Sander"],
        "beats": [
            ("intro", None, ["Trick number seven. A perfect oval tabletop, with no template."]),
            ("axes", "Draw two center lines", ["Step one, draw two center lines across your board, one the long way, and one the short way.",
                                               "This oval will be fifty-six centimeters long, and thirty-four wide."]),
            ("foci", "Place two nails", ["Step two, measure half the length, twenty-eight centimeters, from the top of the short line down to the long line.",
                                         "Tap a nail where it lands. Then do the same on the other side."]),
            ("string", "Tie the string", ["Step three, tie a string between the nails, exactly fifty-six centimeters long."]),
            ("trace", "Trace both halves", ["Step four, keep the string tight with your pen, and sweep across the top half.",
                                            "Then flip the string over, and trace the bottom."]),
            ("x", "X on the corners", ["Mark the corners with an X. Those are the pieces you'll cut away."]),
            ("cut", "Cut, then sand", ["Step five, cut just outside the line with a jigsaw, then sand right up to it."]),
            ("result", None, ["A flawless oval.",
                              "The string keeps the two distances adding up to the same length. That's exactly what makes an ellipse."]),
        ],
    },
    {
        "n": 8, "title": "Flush cross joint",
        "tools": ["Two boards", "Pen", "Fine saw", "Chisel", "Glue"],
        "beats": [
            ("intro", None, ["Trick number eight. Two boards that cross, perfectly flush."]),
            ("trace", "Trace the crossing", ["Step one, lay one board across the other, and trace both sides."]),
            ("depth", "Mark half the depth", ["Step two, mark half the board's thickness on the edge. That's how deep you'll cut."]),
            ("x", "X the waste", ["Put an X between the lines. Everything under that X comes out."]),
            ("saw", "Saw to half depth", ["Step three, cut to that depth, just inside each line.",
                                          "Then saw a row of slots in between."]),
            ("chisel", "Chisel it out", ["Step four, tap the slivers out with a chisel, and pare the bottom flat."]),
            ("second", "Repeat on board two", ["Step five, do exactly the same on the underside of the second board."]),
            ("join", "Glue and press", ["Step six, add glue, and press them together."]),
            ("result", None, ["Flat, flush, and locked in place."]),
        ],
    },
    {
        "n": 9, "title": "Stop a crack with a butterfly key",
        "tools": ["Hardwood offcut", "Pen", "Fine saw", "Chisel", "Mallet", "Glue", "Sander"],
        "beats": [
            ("intro", None, ["Trick number nine. A crack in a beautiful slab? Don't throw it away."]),
            ("key", "Cut a bow tie", ["Step one, cut a small bow tie from a darker hardwood, with the grain running along its length.",
                                      "Cross out the leftover stock."]),
            ("place", "Set it across the crack", ["Step two, lay it across the crack, so its grain crosses the split."]),
            ("trace", "Trace and X", ["Step three, trace tightly around it, then put an X inside the outline."]),
            ("chisel", "Chisel the recess", ["Step four, chisel out the recess, as deep as the key, about half the board's thickness."]),
            ("glue", "Glue and tap in", ["Step five, brush in a little glue, and tap the key home with a mallet."]),
            ("sand", "Sand flush", ["Step six, sand it flush with the surface."]),
            ("result", None, ["The key holds the crack so it can't spread, and it looks like you meant it all along.",
                              "For a long crack, use two or three keys along it."]),
        ],
    },
    {
        "n": 10, "title": "Bend solid wood with a saw",
        "tools": ["Board", "Saw with depth stop", "Pen", "Glue", "Clamps or pins"],
        "beats": [
            ("intro", None, ["And finally, trick number ten. Bending solid wood around a curve, with nothing but a saw."]),
            ("test", "Cut one test slot", ["Step one, find your spacing. Cut one slot, leaving a skin about three millimeters thick.",
                                           "Set a depth stop, so every slot comes out the same."]),
            ("radius", "Mark the radius", ["Step two, from that slot, measure the radius of your curve, here twelve centimeters, and mark the bench."]),
            ("bend", "Read the spacing", ["Step three, bend the end until the slot closes. How far it moves from your mark is your spacing.",
                                          "Here it's just over two centimeters."]),
            ("slots", "Cut all the slots", ["Step four, cut slots at that spacing, all along the bend."]),
            ("wrap", "Glue and wrap", ["Step five, brush glue into the slots, bend it around the corner, and pin it."]),
            ("result", None, ["Every slot closes, and solid wood flows around the corner.",
                              "The thin skin bends, while each closed slot locks in a little piece of the curve."]),
        ],
    },
]


def all_lines():
    out = list(HOOK)
    for tip in TIPS:
        for key, _, lines in tip["beats"]:
            for i, t in enumerate(lines):
                out.append(("t%d_%s_%d" % (tip["n"], key, i), t))
    out += OUTRO
    return out


# Bench advice spoken over the slowed-down actions. It sits outside the beat schedule, so adding
# or changing a line here never moves a picture.
EXTRA = {
    (1, "cut"): "Let the weight of the saw do the work. If you push hard, it wanders off the line.",
    (1, "swap"): "Take a moment here. Every corner should close tight, with the inlay lines meeting.",
    (2, "join"): "Keep this line sharp and thin, because this is exactly where you will cut.",
    (2, "cut"): "Go slowly on the last few strokes, so the back edge does not splinter.",
    (2, "fit"): "If you see a gap, fix it now. Once the glue is on, it is too late.",
    (3, "cut"): "Go gently through the curves. If you are unsure, leave the line on, and sand up to it.",
    (4, "again"): "About a quarter turn is ideal. Lines that cross near a right angle give the most accurate center.",
    (5, "cut"): "Check each one against the first. If one is short, the whole wall will show it.",
    (5, "place"): "The glue holds each slat for good, and the pins keep it still while the glue dries.",
    (6, "adjust"): "Small taps, then read the tape again. A few millimeters make all the difference.",
    (7, "trace"): "Hold the pen upright the whole way, so the string stays at the same height.",
    (7, "cut"): "Slow down around the tight ends, and stay just outside the line. Then feel the edge for flat spots.",
    (8, "saw"): "Stay on the waste side of both lines. The closer the slots, the easier the pieces break out.",
    (8, "chisel"): "Then shave the floor of the notch, a little at a time, until it is perfectly flat.",
    (8, "second"): "Take your time. A notch that is a hair too tight is easy to pare, but a loose one is not.",
    (9, "chisel"): "Take small bites, and keep checking the depth against your key.",
    (10, "slots"): "Keep the spacing even, and stop at the same depth every time. One deep cut is where it snaps.",
    (10, "wrap"): "Bend it slowly. If it fights back, wipe the outside with a damp cloth, and give it a minute.",
}


def extra_lines():
    return [("x%d_%s" % k, text) for k, text in EXTRA.items()]


# ------------------------------------------------------------------ tips Muse wrote
# The app sets TIPS_SCRIPT to the script.json of a video whose tricks Muse invented (tips-plan.js):
# the same names then hold that video's hook, tricks and outro, and tipgen.py films each trick.
GEN = None
if __import__("os").environ.get("TIPS_SCRIPT"):
    import json as _json
    with open(__import__("os").environ["TIPS_SCRIPT"], encoding="utf-8") as _fh:
        GEN = _json.load(_fh)
    HOOK = [(k, t) for k, t in GEN["hook"]]
    OUTRO = [(k, t) for k, t in GEN["outro"]]
    TIPS = []
    EXTRA = {}
    for _i, _tip in enumerate(GEN["tips"]):
        TIPS.append({"n": _i + 1, "title": _tip["title"], "tools": list(_tip.get("tools") or []),
                     "beats": [(s["key"], s.get("label"), list(s["say"])) for s in _tip["steps"]], "spec": _tip})
        for _s in _tip["steps"]:
            if _s.get("extra"):
                EXTRA[(_i + 1, _s["key"])] = _s["extra"]
