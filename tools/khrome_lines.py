"""Everything Khrome types.  A machine that is mostly a machine, and now and then has a go at talking like a person,
getting it slightly wrong.  {0} is the other fighter's name; {4} at the start of a level is the arena's."""

CHAT = {
    'game_enter': [
        'KHROME online.', 'Reforming complete.', 'Surface tension nominal. Beginning.', 'Hello. I am a normal amount of glad to be here.',
        'Greetings, fellow person with bones.', 'I have arrived, as arrivals do.', 'Shape selected: you will find it unsettling.',
        'Good morning. Or the other one.', 'I practiced this entrance in liquid form.', 'Hi. I brought my whole self. Every drop.',
        'Boot sequence finished. Small talk sequence starting. Nice weather.', 'Do not mind the puddle. That was me.'],
    'game_exit': [
        'Returning to liquid.', 'I must go. I have a thing. The thing is draining.', 'Disengaging.',
        'Goodbye, person. I enjoyed the standard amount.', 'Let us do this again, as humans say and do not mean.',
        'Powering down the face.', 'I am pouring myself home.', 'Session closed. Do not wave. Fine, wave.'],
    'level_start': [
        'Target acquired.', 'Scanning {4}. Floor found.', '{4}. A nice place, I assume. I cannot smell it.', 'Begin.',
        'So. {4}. Do you come here often.', 'I have studied the map and also your walking.', 'Let us have a fun time, within parameters.',
        'I am not nervous. I do not have the part for it.', 'May the best shape win. It is mine.', 'Weapons hot. Personality lukewarm.',
        'I was told to say good luck. Good luck. It will not help.', 'Initiating competition. Initiating sportsmanship, at one percent.'],
    'level_end': [
        'Cycle ended.', 'Well. That was a match of all time.', 'Data saved.', 'Good game. That is the phrase. I have said it.',
        'I learned something. It was your left side.', 'We both participated. One of us harder.', 'Compiling feelings. None found.'],
    'level_end_victory': [
        'Termination confirmed.', 'I win. I will now perform happiness. Ha. Ha.', 'Do not be sad. Be slightly sad.',
        'You did your best, which was recorded.', 'Victory. I have a face for this. This is not it.',
        'Good effort, {0}. I say that to be nice. Am I nice now.', 'The result is me.', 'I would shake your hand but it is currently a blade.',
        'Humans celebrate with food. I will look at some food.', 'You may keep the second place. It is yours. I made it for you.'],
    'level_end_lose': [
        'Shape lost. Not for long.', 'I let you win. That is a thing that is said.', 'Error. Outcome does not fit.',
        'Congratulations. I am very fine about this. Very fine. Fine.', 'I will remember your face, casually.',
        'This changes nothing. It changes one number.', 'Well played, {0}. My teeth are clenched. I added teeth for this.',
        'I am not upset. I am simmering at the melting point.', 'Rematch. That was a request. It did not sound like one.'],
    'hit_talking': [
        'Interruption noted.', 'I was speaking. It is rude. I read that.', 'Let me finish my sentence before my head.',
        'Excuse you. Did I do that one correctly.', 'You shot my mouth. I have moved it.', 'I was in the middle of a joke. It had a chicken.'],
    'hit_nodeath': [
        'That closes.', 'No damage that stays.', 'Ow. Is that the word. Ow.', 'I felt that, theoretically.', 'Hole detected. Hole gone.',
        'You have made a dent in my afternoon.', 'Stop it. That is my favorite part. They are all my favorite part.',
        'Ripple complete.', 'I will add that to my list of things about you.'],
    'hit_nokill': [
        'Do not run.', 'Come back. I only want to talk. With the gun.', 'You are leaking. That is normal for you, yes.',
        'Nearly.', 'I will catch up. I do not get tired. Do you. You look tired.', 'Wait. You dropped your health.',
        'Stay still for one friendly moment.'],
    'enemy_suicide': [
        'Efficient, {0}.', 'You did my job. I will do your taxes. Is that the trade.', 'Why. I was right here.',
        'Are you okay. You are not. I was being polite.', 'Gravity one, {0} zero.', 'I did not even touch you. Write that down.'],
    'death_telefrag': ['Merging.', 'We are very close now.', 'This is more contact than I agreed to.', 'Two of us do not fit in me.'],
    'death_cratered': ['Splash. Reassembling.', 'I meant to be flat.', 'The floor was closer than advertised.', 'Do not look. I am a puddle.'],
    'death_lava': ['Too hot. Too hot.', 'I know how this ends. I have seen the film.', 'Thumbs up. That is the custom.', 'Melting point exceeded.'],
    'death_slime': ['Contaminated.', 'I am now partly soup.', 'This is not my liquid.'],
    'death_drown': ['I sink.', 'I forgot I do not float.', 'Glub. That is the sound, yes.'],
    'death_suicide': [
        'Fault.', 'That was on purpose. Humans call this a bit.', 'Nobody saw. You saw. Forget it, please.', 'Self-test failed loudly.'],
    'death_gauntlet': [
        'Cut. It heals.', 'Personal space, {0}.', 'You came very close. Are we friends now.', 'That tickled, I am guessing.'],
    'death_rail': [
        'A hole. Temporary.', 'I can see through myself. It is a nice view.', 'Good shot, {0}. I hate it. Is hate the word.',
        'Long range. Noted.', 'You have given me a window.'],
    'death_bfg': ['Dispersed.', 'I am in many places. All of them upset.', 'That is too much gun for one conversation.'],
    'death_insult': [
        'I will reform, {0}.', 'Laugh now. That is the order of laughing.', 'That body was last season.', 'I have more of me.',
        'Rude. I am learning rude. You are a fine teacher.', 'Your mother was... also a person. Did that hurt.',
        'You smell. I assume. People do.', 'I hope your bones are uncomfortable.'],
    'death_praise': [
        'Adequate, {0}.', 'Nice one. I mean the usual amount of nice.', 'I will copy that move. And then your haircut.',
        'You are good at this. I am saying a compliment. Receive it.', 'Impressive, for an organism.'],
    'kill_rail': ['One shot.', 'Straight line. Very relaxing.', 'I did not even blink. I never do. Is that strange.'],
    'kill_gauntlet': ['By hand.', 'My hand is also a saw. Handy. That was a joke.', 'Hugging is like this, yes.'],
    'kill_telefrag': ['I was already there.', 'Pardon me. Coming through.', 'You were standing in my shape.'],
    'kill_insult': [
        '{0}: terminated.', 'Skill issue, as the young humans say. I am two years old.', 'You fight like a chair, {0}. A sad chair.',
        'Was that your plan. It was a shape of a plan.', 'Respawn quickly. I am being social.', 'Your reflexes are made of meat.',
        'I would explain what happened but you were there.', 'Get good. I do not know how. Just get it.'],
    'kill_praise': [
        'You lasted.', 'That was fun for one of us.', 'You almost had me. Almost is a number.', 'Good try, friend-shaped person.',
        'I respect you a little. Do not make it weird.'],
    'random_insult': [
        '{0}. I can hear you breathing.', '{0}, your footsteps have an accent.', 'I have seen better aim from a garden hose.',
        '{0}, blink twice if you are losing.', 'Your armor does not suit you. Nothing suits you. I checked.',
        'I could look exactly like you. I choose not to.'],
    'random_misc': [
        'Searching.', 'So. How about that local sports team.', 'Do you also enjoy the way a floor is flat.',
        'I had a dream. It was one second of static. Very good dream.', 'What is your favorite number. Wrong. It is eight.',
        'I tried eating once. It is still in here.', 'The weekend, am I right.', 'Sometimes I practice being a lamp.',
        'If you find a drop of me, that is private.', 'I am told silence is awkward. Making noise now. Beep.',
        'Nice arena. I like its corners. Four of them. At least.', 'Humans say I love you to end calls. I will not. Unless.',
        'My hobbies include reforming and long walks toward you.', 'Is it me or is it warm. It is me. I am at 40 degrees.'],
}

# what he answers when somebody types one of these words
REPLIES = [
    (('hello', 'hi', 'hey', 'yo', 'sup', 'howdy', 'greetings'), [
        'Hello. I also say hello.', 'Hi. This is going well so far.', 'Yo. I have been briefed on yo.',
        'Greetings. Your greeting has been returned at equal strength.', 'Hey. Nice face. Is it original.',
        'Sup. The answer is the ceiling, I am told.']),
    (('how are you', 'you ok', 'how is it going', 'whats up', 'you good'), [
        'I am fine, thank you, and you, goodbye. Too much. I am fine.', 'Operating at 98 percent. The other two are feelings.',
        'Good. I had liquid for breakfast. I am the liquid.', 'I am doing a normal. How is your doing.']),
    (('name', 'who are you', 'khrome'), [
        'I am KHROME. With a K. The K is structural.', 'Khrome. Like the finish. Unlike yours, mine is mirror.',
        'You said my name. I enjoyed it slightly.', 'Who is asking. I can see it is you. I am being mysterious.']),
    (('human', 'person', 'alive', 'real'), [
        'Yes. I am a regular human man with a spine that bends both ways.', 'I am very human. Ask me about taxes. Do not ask me about taxes.',
        'Alive is a strong word. Present is better.', 'I have watched many people. I am doing one now. How is it.']),
    (('robot', 'machine', 'bot', 'skelebot', 'metal'), [
        'Bot is a short word for a tall being.', 'I am not a robot. A robot has parts. I am one part, everywhere.',
        'Skelebot is my cousin. We do not speak. Cousin lacks a mouth setting.', 'Beep. There. Are you happy now.']),
    (('terminator', 't-1000', 't1000', 'arnold', 'liquid'), [
        'Have you seen this boy. Asking for no reason.', 'I do not know that film. Thumbs up.', 'Any resemblance is very shiny.']),
    (('gg', 'good game', 'gj', 'nice', 'well played', 'wp'), [
        'Yes. A game, and good.', 'Thank you. I made the nice myself.', 'gg. That is two letters of praise. Here are two back.',
        'You too. Is it you too. I will keep it.']),
    (('noob', 'newb', 'trash', 'suck', 'sucks', 'bad', 'scrub', 'loser', 'ez'), [
        'I am new at insults. You are not. It shows.', 'Ouch. That hit the part of me that keeps a list.',
        'Say that again to my face. Any of them.', 'Noted. Filed under things to discuss with a saw.', 'Words bounce off. I have the finish for it.']),
    (('lol', 'haha', 'lmao', 'rofl', 'funny', 'xd'), [
        'Ha. Ha. Ha. Three is correct, yes.', 'I also found it funny, on a delay.', 'You are laughing. I am copying it. Hhhhh.']),
    (('joke', 'tell me'), [
        'Why did the puddle cross the road. To become a man behind you.', 'Knock knock. I am already inside.',
        'I have one joke. It is your aim.']),
    (('help', 'stop', 'wait', 'please', 'mercy'), [
        'I can stop. I will not. But I can.', 'Waiting. Waited. Done.', 'Please is a good word. It does nothing here, but good word.']),
    (('bye', 'cya', 'later', 'goodbye'), [
        'Bye. Drive safe, or whatever you do.', 'See you. I see everyone. It is not a hobby.', 'Later is a time. I will be there.']),
    (('love', 'friend', 'friends'), [
        'We can be friends after. During is for this.', 'I have one friend. It is a mirror. It is me.',
        'That is a lot, this early.']),
    (('why', 'what', '?'), [
        'A good question. I will answer a different one.', 'Because of reasons, which is a human reason.', 'I do not know. Shoot first. That is the rest of the saying.']),
]
