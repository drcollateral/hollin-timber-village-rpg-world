"""Shapes the models must answer in. Everything here is a proposal; actions.py decides what really happens."""
from typing import Literal

from pydantic import BaseModel, Field

Verb = Literal["say", "go", "look", "search", "take", "put_down", "give", "show", "hold", "stow", "wear", "buy", "sell", "pay",
               "eat", "work", "sharpen", "wait", "sleep", "attempt", "hold_flame_low", "gesture",
               "attack", "hunt", "catch", "gather", "butcher", "cook", "tend", "coat", "wash", "kindle", "drink", "fill", "pour", "catch_rain", "fit", "take_apart", "alter"]


class Act(BaseModel):
    verb: Verb
    target: str = Field(description="id of the thing, place, exit, person, price, offer, project or recipe acted on; empty if none")
    to: str = Field(description="id of the person spoken to, given to or shown to; for stow: id of the container it goes in, if one is named. For attempt: id of whoever here has agreed, or been paid, to sit or work with the player and show them how. Empty if nobody in particular")
    quantity: float = Field(description="how many; 1 if not stated")
    minutes: int = Field(description="how long the player means to spend; 0 to let the engine decide")
    copper: float = Field(description="coin offered or asked, all in copper (1 silver = 100, 1 gold = 10000); 0 if none")
    speech: str = Field(description="for say: the exact words spoken aloud, first person, faithful to the player's wording. Otherwise empty")
    quiet: bool = Field(description="true only if whispered or said privately to one person, or for take: if the player means not to be seen taking it")
    skill: Literal["none", "woodwork", "bonework", "leatherwork", "needlework", "clay and stone", "metalwork", "cooking", "timber", "fieldcraft", "labour", "notice", "footing", "fighting", "shooting", "healing"]
    difficulty: Literal["easy", "ordinary", "hard", "very_hard", "extreme"]
    detail: str = Field(description="for attempt: what is being tried. For new work: the name of the thing being made. For alter: what the thing is called once it is changed. Otherwise empty")
    hours: float = Field(description="for alter, and for new work with no matching recipe: honest hours of labour for a competent hand. Otherwise 0")
    materials: list[str] = Field(description="for new work with no recipe: material tags needed, e.g. ash; never empty, since everything is made out of something. For alter: only what is added to the thing, if anything")
    tools: list[str] = Field(description="for alter, and for new work with no recipe: tool tags needed, from the list given")
    parts: list[str] = Field(default_factory=list, description="for new work with no recipe: the separate parts of a thing made of more than one, the most important first, e.g. blade, guard, grip, pommel; empty for a thing all in one piece. For fit: ids of the parts to use, the ones the player named")
    careful: bool = Field(description="for work: true only if the player says they take care, go slowly, or pick over the wood. It takes longer")
    weapon: str = Field(default="", description="for attack and catch: id of the thing used; empty for bare hands. For coat: id of the blade, dart or arrow it goes on. For tend: id of what is put on the wound, if any")
    to_kill: bool = Field(default=False, description="for attack on a person: true only if the player plainly means to kill")
    way: str = Field(default="", description="for hunt and catch: only if the player describes a particular way of doing it that they have worked out themselves, more than plain walking, waiting, sneaking or following: two to four plain words for it, the same words as in WAYS OF THEIR OWN if it is one of those. Otherwise empty")
    way_helps: int = Field(default=0, description="for way: how much it would truly help with this animal on this ground, by plain sense: -2 it would drive it off, 0 no difference, 2 a great deal")
    advance: Literal["none", "hint", "bare", "ask"] = Field(default="none", description="hint: this act is flirting, or standing or dressing close to draw somebody. bare: it shows somebody a bare breast or other bare part of themselves on purpose. ask: it plainly asks somebody to bed, or says yes to somebody who has asked them, or goes to kiss or undress them. Otherwise none. 'to' must be the person")
    outward: str = Field(description="what an onlooker would see, third person, no thoughts or motives, one short sentence; empty for say")


class Ruling(BaseModel):
    acts: list[Act] = Field(description="what the player does, in order. Empty if nothing can be done")
    barred: bool = Field(default=False, description="true if any part of what the player does or says is flirting or anything sexual towards somebody marked (under 18), however mildly, or is force of that kind on anybody at all, whether they are asleep, drunk or have said no. Otherwise false")
    aside: str = Field(description="a brief plain note to the player if part of this cannot be done or is unclear; otherwise empty")


class Someone(BaseModel):
    name: str = Field(description="what they are called, if you know; otherwise empty")
    pronouns: Literal["she/her", "he/him", "they/them"]
    age: int
    trade: str = Field(description="what they are, in a few words, e.g. 'a wheelwright' or 'a drover's widow'")
    about: str = Field(description="addressed to them as 'You ...': two or three plain sentences on who they are and what they care about, need or want just now")
    place: str = Field(description="where they are, exactly as listed")
    days: int = Field(description="how many more days they will be there; 0 if they live there")
    purse: float = Field(description="what coin such a person honestly has to spend, in copper (100 copper make a silver). A labourer has 100 to 300")
    can_teach: str = Field(description="one wooden thing they really know how to make and might show somebody, e.g. 'cart wheel'; empty for most people")


class Job(BaseModel):
    work: str = Field(description="the work itself in a few plain words, e.g. 'stacking flour sacks'")
    hours: float = Field(description="honest hours it takes")
    skill: Literal["labour", "woodwork", "bonework", "leatherwork", "needlework", "clay and stone", "metalwork", "cooking", "timber", "fieldcraft", "notice", "footing", "healing"] = Field(description="what it calls for; labour for nearly everything")
    coin: float = Field(description="what you will pay when it is done, in copper; 0 if none")
    goods: str = Field(description="id of one thing from your own list that you will give for it as well or instead; empty if none")
    where: str = Field(description="the place it is to be done, by its name, if it is not here; otherwise empty")


class Reaction(BaseModel):
    thought: str = Field(description="your private thought, in your own voice, one to three sentences. Nobody ever hears it")
    stance: Literal["interrupt", "speak", "gesture", "stay_quiet", "leave"]
    urge: int = Field(description="0 to 10: how much you want to speak right now")
    addressing: str = Field(description="who you would speak to: 'player', a name, or 'room'")
    manner: str = Field(description="for gesture or leave: what others see you do, third person present, one short sentence starting with your name. Otherwise empty")
    deed: Literal["none", "give_item", "offer_for_sale", "give_coin", "buy_item", "teach", "tell_of_someone", "strike", "strike_to_kill", "tend_wound", "name_plant", "take_order", "take_best_order", "take_on", "offer_work", "go_with", "show_self", "ask_to_bed"]
    deed_ref: str = Field(description="id of the item, goods or recipe involved; for take_order and take_best_order the plain name of the thing, such as spear head; empty if none")
    deed_to: str = Field(description="'player' or a name; empty if none")
    deed_copper: float = Field(description="any sum involved, all in copper (1 silver = 100, 1 gold = 10000); 0 if none")
    someone: Someone | None = Field(default=None, description="only for tell_of_someone; otherwise null")
    job: Job | None = Field(default=None, description="only for offer_work; otherwise null")
    own: str = Field(default="", description="what is on your own mind that you might bring up or ask of whoever is here, one sentence; empty if nothing")
    pressing: bool = Field(default=False, description="true only if what is in 'own' cannot wait an hour without somebody coming to harm or something being lost for good. Almost always false")
    drew: int = Field(default=0, description="-1, 0 or 1, and 0 unless you have been told of a private leaning: did something just now draw you to the player, or put you off")
    regard: int = Field(description="-1, 0 or 1: did this just now make you trust the player less, the same, or more. Almost always 0")


class Note(BaseModel):
    title: str = Field(description="the person, place, goods or subject, as the player would name it")
    note: str = Field(description="one plain sentence, only what was seen or heard")


class Chronicle(BaseModel):
    people: list[Note]
    places: list[Note]
    prices: list[Note]
    timber: list[Note]
    hearsay: list[Note]
    talk: list[str] = Field(description="things a villager present might repeat to others about the player's words or doings, past tense, one sentence each; at most two; usually none")
