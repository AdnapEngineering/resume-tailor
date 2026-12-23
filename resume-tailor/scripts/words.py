"""Verbs that open a resume bullet, in any field. Read by check_variant.py (sentence shape) and
init_profile.py (telling a line that says what someone did from a job header)."""
import re

IRREGULAR = {
    "built", "led", "ran", "wrote", "cut", "rebuilt", "made", "drove", "took", "set",
    "grew", "caught", "brought", "taught", "won", "held", "kept", "shipped", "split",
    "spun", "began", "chose", "found", "gave", "met", "put", "sent", "shot", "sold",
    "oversaw", "rewrote",
    "beat", "became", "bid", "bore", "bought", "broadcast", "broke", "cast", "cowrote", "dealt",
    "drew", "fed", "felt", "flew", "forecast", "foresaw", "fought", "got", "hit", "knew", "laid",
    "left", "lent", "let", "lit", "lost", "meant", "outbid", "outgrew", "outsold", "overcame",
    "overtook", "paid", "quit", "read", "rebid", "redid", "redrew", "remade", "reset", "resold",
    "rode", "rose", "said", "sang", "sat", "saw", "shrank", "sought", "spent", "spoke", "spread",
    "bent", "bled", "bound", "dug", "drank", "fit", "ground", "hung", "rang", "shook", "slid", "tore", "wound",
    "stood", "strove", "struck", "swam", "swept", "swung", "thought", "threw", "told", "undertook",
    "underwent", "underwrote", "upheld", "withdrew", "withheld", "wove",
}
# Verbs that open a bullet in the present tense, accepted only under a role that is still running.
PRESENT = set("""
    accelerate achieve act adapt administer advise advocate align analyze answer apply architect arrange
    assemble assess assign assist audit author automate balance bill brief bring budget build buy calculate
    calibrate care carry chair champion check clean close coach collaborate collect communicate compile
    complete compose conduct configure consult contribute control convert coordinate counsel create
    cultivate curate cut debug define deliver deploy design develop diagnose direct dispense document
    draft draw drive earn edit educate enable enforce engineer ensure establish estimate evaluate examine
    execute expand facilitate file forecast forge formulate foster fulfill generate grade grow guide handle
    head help hire host identify implement improve increase influence inform inspect install instruct
    integrate interpret interview investigate keep launch lead liaise lift lower maintain make manage map
    measure mediate mentor migrate model moderate modernize monitor negotiate obtain onboard operate
    optimize order orchestrate organize originate outline overhaul oversee own partner perform pilot pitch
    plan position prepare present prevent price process procure produce program promote propose prospect
    protect provide publish purchase qualify raise rebuild reconcile record recruit redesign reduce refine
    renew repair replace report represent research resolve respond restore review revise run safeguard scale
    schedule screen secure select sell serve service set shape ship source speak specify staff standardize
    steer streamline strengthen structure supervise supply support survey sustain synthesize tailor teach
    test track train transform translate transport treat triage troubleshoot tune tutor underwrite unify
    update upgrade validate verify visit win work write
    accompany admit bake bathe braze calm cater chart code comfort cook cultivate cut dance discharge dispatch
    dress drill educate enroll escort excavate fabricate feed fit fix frame grease greet grind groom harvest
    haul immunize inspect inventory irrigate lay litigate load machine mix mop observe operate pack paint
    patrol perform pipe plant plate play plumb pour precept prep prescribe prune rebuild receive register
    rehearse restock rewire rig rotate sand sanitize seat sew solder stack stage stitch stock sweep take tend
    transcribe transfer translate transport trim unload upsell vaccinate ventilate wash wax weigh weld wire
""".split())


def opens_with_verb(word, current):
    """True for a past-tense opening verb or, under a role that is still running, a present-tense one."""
    w = re.sub(r"^(?:co|re|pre|out|over|under|cross)-", "", word)
    if w.endswith("ed") or w in IRREGULAR:
        return True
    return current and (w in PRESENT or (w.endswith("s") and (w[:-1] in PRESENT or w[:-2] in PRESENT
                                                              or w[:-3] + "y" in PRESENT)))
