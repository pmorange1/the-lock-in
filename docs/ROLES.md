# Role List & Win Conditions

## Always Present

### Archivist (open role, hidden agenda)
Full knowledge of every dossier, timeline, and the true solution. No mechanical restrictions.  
Agenda is secretly one of: Loyal, Corrupt, Self-Interested, Chaotic, or Vengeful.

**Win conditions by agenda**
- **Loyal**: Group correctly names the Killer.
- **Corrupt**: Group fails to name the Killer.
- **Self-Interested**: Your own side-crime (if any) stays hidden.
- **Chaotic**: Final vote is split or the group is highly divided.
- **Vengeful**: The true Killer is correctly named and suffers clear social/reputational damage in the final discussion.

---

## Killer (exactly 1)

### The Killer
Administered the poison.

**Not named by the final majority**: +3.  
**Special objective**: The group never reconstructs how you got through the inner door (your method stays secret).  
**Personal secret**: your motive stays hidden.

---

## Access Roles (draw 2–3)

### Router
Created a camera / Wi-Fi blackout window.

**Special objective**: Your involvement in the blackout stays hidden, or is understood only in a way that does not lead to you being named as Killer.

### Lock Specialist
Opened or enabled opening of the inner door under special conditions.

**Special objective**: The group does not correctly reconstruct how the inner door was opened at the critical time, **or** correctly reconstructs it but does not name you as Killer.

### Lookout
Watched the hallway and holds accurate private timing knowledge.

**Special objective**: State PRIVATE or SHARED in your final submission. PRIVATE scores if your secret stays hidden; SHARED scores if the majority names the Killer.

### Keyholder
Holds or shared a PIN / access code.

**Special objective**: Your possession or sharing of the code does not lead the group to name you as Killer.

---

## Financial Roles (draw 1–2)

### Kitty Thief
Took the main cash envelope.

**Special objective**: Avoid being correctly identified as the one who took the main cash (or be identified only after the Killer is already named).

### Skimmer
Skimmed the deposit / float (the Archivist often holds this).

**Special objective**: Your skim stays hidden or is understood as separate from the murder.

### Fraud Partner
Partner in the fake-invoice / financial irregularity.

**Special objective**: Avoid correct identification as the Fraud Partner (whether or not you are the Killer).

### Blackmailer
Holds leverage over another player.

**Special objective**: Your leverage remains secret or is used without exposing you as Killer.

---

## Information Roles (draw 1–2)

### Witness
Saw or overheard something decisive.

**Special objective**: The final majority names the Killer.

### Rumourmonger
Can inject public hearsay.

**Special objective**: At least one of your rumours is believed or discussed seriously by the majority.

---

## Wildcard Roles (draw 0–2)

### Frame Artist
Can plant false evidence.

**Special objective**: At least one planted item is taken seriously in the Evidence Challenge or final theory.

### Protector
Trying to shield someone specific.

**Special objective**: The protected person is not named Killer (or is named only if they truly are).

### Double-Dealer
Has a private rivalry / secondary agenda.

**Special objective**: Your rival is damaged or exposed in the final discussion.

### Misinformed
Holds a credible but false private clue naming two people, neither of whom is the Killer.

**Special objective**: Your final vote is for neither name in your clue.

### Record Keeper
Holds notes confirming two players' smart-lock IDs.

**Special objective**: The final majority names the Killer while your note-taking stays secret.

### Chaos Agent
Thrives on confusion.

**Special objective**: The final vote is split or the majority is wrong.

---

Exact dossier text and mechanical resolution rules live in the generation pipeline and per-role ability table.

`roles.py` and `score.py` are the source of truth for objectives and scoring; this page summarises them.
