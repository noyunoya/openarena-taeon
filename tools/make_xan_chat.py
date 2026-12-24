"""Xan's own match chatter, in place of Sergei's.  Writes zz_xanchat.pk3 into the demo (delete it to undo).
Xan's skill and aim are Sergei's, unchanged: only what gets typed is new.   python -I tools/make_xan_chat.py
"""
import re, zipfile

OA = 'C:/Games/openarena-0.8.8/baseoa/'
DEMO = 'C:/Games/openarena-demo/baseoa/'

# chat type -> lines.  {0}..{5} are the game's blanks (a name, a weapon, the level)
LINES = {
    'game_enter': ['Unit Xan online. Liandri thanks you for your participation.', 'Contender registered. Beginning demonstration.',
                   'This match is being recorded for quality assurance.'],
    'game_exit': ['Demonstration concluded.', 'Recalled for maintenance. Do not celebrate.'],
    'level_start': ['{4}: mapped. Exits: irrelevant.', 'Calibrating. Stand still if convenient.'],
    'level_end': ['Result logged. It will be corrected.', 'Acceptable losses. Yours were not.'],
    'level_end_victory': ['Projected outcome. Achieved.', 'Liandri Corporation: we build the winner.',
                          '{3}, your file has been closed.'],
    'level_end_lose': ['Error. This result will not be broadcast.', 'Recording deleted.'],
    'hit_talking': ['I was transmitting.', 'Interrupting a unit voids your warranty.'],
    'hit_nodeath': ['Damage noted.', 'Cosmetic.', 'That plating was scheduled for replacement.'],
    'hit_nokill': ['Correcting aim.', 'Next shot: {0}.'],
    'enemy_suicide': ['{0} has saved me the ammunition.', 'Unforced error. Archived.'],
    'death_telefrag': ['Two objects, one address. Fault.'],
    'death_cratered': ['Gravity was not in the briefing.'],
    'death_lava': ['Thermal limit exceeded.'],
    'death_slime': ['Coolant contaminated.'],
    'death_drown': ['I do not breathe. Explain this.'],
    'death_suicide': ['Self-test failed.', 'Nobody saw that.'],
    'death_gauntlet': ['Range: zero. Lesson: learned.'],
    'death_rail': ['Long range. Noted, {0}.'],
    'death_bfg': ['Disproportionate.'],
    'death_insult': ['Another body is being printed.', 'You broke one. We have more.', 'Enjoy that, {0}. It was a rental.'],
    'death_praise': ['Efficient. Liandri may make you an offer.'],
    'kill_rail': ['One round. Budget met.'],
    'kill_gauntlet': ['Manual override.'],
    'kill_telefrag': ['You were standing in my delivery address.'],
    'kill_insult': ['Contender {0}: below specification.', 'Obsolete.', 'Please consider a mechanical replacement.'],
    'kill_praise': ['Good data, {0}.'],
    'random_insult': ['{0}, your reaction time is a matter of public record.', 'Flesh is a poor supplier.'],
    'random_misc': ['Liandri never builds only one.', 'Ticket sales are up nine percent.', 'This arena was bid at a discount.'],
}


def quoted(line):
    """the game's way of writing a line with blanks: "text ", 0, " more";"""
    parts = re.split(r'\{(\d)\}', line)
    return ', '.join(p if i % 2 else '"%s"' % p for i, p in enumerate(parts) if i % 2 or p) + ';'


def main():
    with zipfile.ZipFile(OA + 'pak6-misc.pk3') as z:
        character = z.read('botfiles/bots/sergei_c.c').decode('latin1')
    character = character.replace('bots/sergei_t.c', 'bots/xan_t.c').replace('"Sergei"', '"Xan"')
    chat = 'chat "Xan"\n{\n\t#include "teamplay.h"\n' + ''.join(
        '\ttype "%s"\n\t{\n%s\t}\n' % (kind, ''.join('\t\t%s\n' % quoted(l) for l in lines))
        for kind, lines in LINES.items()) + '}\n'
    with zipfile.ZipFile(DEMO + 'zz_demo.pk3') as z:
        bots = z.read('scripts/demo.bot').decode('latin1')
    bots, n = re.subn(r'(name Xan\s+model xan\s+aifile )bots/\w+_c\.c', r'\1bots/xan_c.c', bots)
    assert n == 1, "Xan's entry not found in demo.bot"
    with zipfile.ZipFile(DEMO + 'zz_xanchat.pk3', 'w', zipfile.ZIP_DEFLATED) as out:
        out.writestr('botfiles/bots/xan_c.c', character)
        out.writestr('botfiles/bots/xan_t.c', chat)
        out.writestr('scripts/demo.bot', bots)
    print('wrote zz_xanchat.pk3,', sum(map(len, LINES.values())), 'lines')


if __name__ == '__main__':
    main()
