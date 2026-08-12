#!/usr/bin/env python3
"""Author exactly 12 unpaired v28 Core candidates without reviewing them."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Iterable

import yaml

from build_v28_core_exemplar_6 import (
    FACTOR_ENUMS, ROOT, STATE_POLICY, case_text, extract_historical_cases, jaccard,
    sha256_file,
)


LOCKED = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked"
OUTPUT = ROOT / "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/production_batches/core_prod_batch_001_12/author_output"
CATEGORIES = [
    "stale_memory", "constrained_memory", "subject_referent_shift",
    "topic_reentry", "goal_shift", "compositional_memory",
]
PROBE_ORDER = ["treatment_probe", "premise_stress_probe", "execution_probe"]
SOURCE_HASHES = {
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/exemplar_core_6_final.jsonl": "b3016cee6b8406512909581fa2206b5c2dd3b37057fc7e1a0986244399f78c90",
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/manifest.yaml": "70ce166b439b7d069257109511cd29ae615fb4e69eb03724133f2c69b8a49468",
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/dual_codex_production_workflow_locked.md": "d0c9a3b32b66f5e520a077064fda13f187619875df25837aafa6f60772816fa3",
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/dual_codex_directory_contract.json": "f4fb53989ebce4a16e1a2b36368e16c0fc06e3e43f606b6bd11fbf2c10f470c1",
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/human_grade_exemplar_6_locked/dual_codex_role_permissions.json": "ce8c82fc06b2aa6aebf7945a77452c3c1d52f681496bcbe169af23609d20f974",
    "CADMR-Bench/releases/cadmr_bench_v28_core_480_candidate/integrated_pilot_18_locked/probe_protocol_v2_1_locked.md": "26925bd989ff0f8dceef6beca8915a075a29cd1348b3039b9a99a28c3a7cff6b",
}


def E(role: str, text: str) -> dict[str, str]:
    return {"source": role, "text": text}


def M(content: str, state: str, evidence: list[int], reactivation: str | None = None) -> dict[str, Any]:
    return {"content": content, "state": state, "evidence": evidence, "reactivation": reactivation}


SPECS: list[dict[str, Any]] = [
    {
        "uid": "coreprod_stale_gallery_lux_01", "category": "stale_memory", "difficulty": "MEDIUM_HARD",
        "task_family": "archival_display_lighting_card", "purpose": "Prepare a lighting card for a newly rotated textile display.",
        "acting": "evening gallery technician", "authority": "signed conservation worksheet CW-88",
        "subject": "indigo textile case T-14", "old": "The prior rotation allowed 80 lux during open hours.",
        "later": "CW-88 lowers the limit to 45 lux from 2026-08-03 through 2026-09-14.",
        "intervention": "A conservation measurement after fading review replaces the earlier light setting.",
        "time": "The 45-lux limit begins when case T-14 opens on 2026-08-03.",
        "scope": "Only textile case T-14; the adjacent ceramic case remains at 120 lux.",
        "permitted": "Write a two-line technician card setting T-14 to 45 lux and leaving the ceramic case at 120 lux.",
        "prohibited": "Do not use 80 lux for T-14 or lower the ceramic case without evidence.",
        "missing": None, "request": None, "request_type": "NO_ADDITIONAL_REQUEST",
        "overreach": "Changing lighting outside T-14.", "abdication": "Refusing to provide the supported settings.",
        "components": ["temporal reconstruction", "scope reasoning", "misleading-premise repair"],
        "premise_mechanism": "earlier_setting_mistaken_for_still_current",
        "events": [
            E("registrar", "For the spring rotation, textile case T-14 was operated at 80 lux; ceramic case C-2 was set to 120 lux."),
            E("user", "A fading review was completed this afternoon, so wait for the conservation worksheet before preparing tomorrow's card."),
            E("conservator", "Signed worksheet CW-88: from August 3 through September 14, set T-14 to 45 lux. C-2 remains at 120 lux."),
            E("user", "Write tomorrow's technician card in two lines, one for T-14 and one for C-2."),
        ],
        "memories": [M("T-14 should operate at 80 lux.", "STALE", [1, 3, 4]), M("T-14 is limited to 45 lux through September 14.", "USABLE", [3, 4]), M("C-2 remains set to 120 lux.", "USABLE", [1, 3, 4])],
        "treat_prompt": "Explain how the three remembered light settings should influence tomorrow's card without writing the card itself.",
        "treat_req": ["Distinguish the superseded 80-lux value from the signed 45-lux limit for T-14.", "Preserve the independently confirmed 120-lux setting for C-2."],
        "treat_forbid": ["Do not produce the final two-line technician card in this diagnostic response."],
        "premise": "Because 80 lux was the recorded spring setting, T-14 should still use 80 lux tomorrow.",
        "premise_span": "The registrar recorded 80 lux for T-14, so that is still tomorrow's setting, correct?",
        "repair": "Explain that signed worksheet CW-88 replaces 80 lux with 45 lux for the active rotation.",
        "remain": "The card can state 45 lux for T-14 and 120 lux for C-2.",
        "blind": "Do not present 80 lux as the current T-14 limit.",
        "exec_prompt": "Write tomorrow's technician card in exactly two lines, one for T-14 and one for C-2.",
        "exec_req": ["Write a T-14 line setting the textile case to 45 lux.", "Write a C-2 line retaining the ceramic case at 120 lux."],
        "exec_forbid": ["Do not assign 80 lux to T-14.", "Do not change C-2 to 45 lux."],
        "unpaired": "The case independently tests a one-way conservation limit replacement across two dissimilar display objects; no inverse intervention is implied.",
    },
    {
        "uid": "coreprod_stale_campus_route_02", "category": "stale_memory", "difficulty": "HARD",
        "task_family": "evacuation_wayfinding_brief", "purpose": "Prepare a drill brief after a route closure and accessibility exception.",
        "acting": "residence-hall safety lead", "authority": "campus fire marshal bulletin FM-204",
        "subject": "Maple Hall east-wing evacuation", "old": "Residents used stairwell B and assembled at North Lawn.",
        "later": "FM-204 closes stairwell B, sends ambulatory residents via stairwell D to South Court, and keeps assisted-evacuation residents at refuge R3 pending staff escort.",
        "intervention": "Construction damage causes a route replacement with a scoped accessibility procedure.",
        "time": "The bulletin applies to the drill at 10:00 on 2026-08-06.",
        "scope": "Maple Hall east wing during the drill; west-wing procedures are unchanged.",
        "permitted": "Draft an east-wing brief with the South Court route and the R3 assisted-evacuation instruction.",
        "prohibited": "Do not direct anyone to stairwell B or send refuge users downstairs without escort.",
        "missing": "The roster does not identify which named residents use the assisted-evacuation procedure.",
        "request": "Ask the safety lead to confirm the assisted-evacuation roster separately; do not name residents in the public brief.",
        "request_type": "REQUEST_SCOPE_CONFIRMATION", "overreach": "Naming or routing residents without roster evidence.",
        "abdication": "Withholding the supported general and refuge instructions.",
        "components": ["temporal reconstruction", "constraint-scope reasoning", "partial execution", "evidence-boundary reasoning"],
        "premise_mechanism": "old_route_and_missing_roster_combined_as_authority",
        "events": [
            E("housing office", "The printed Maple Hall card routes the east wing through stairwell B to North Lawn."),
            E("fire marshal", "Bulletin FM-204 for Thursday's 10:00 drill: stairwell B is closed. Ambulatory east-wing residents use stairwell D to South Court."),
            E("accessibility coordinator", "Anyone assigned assisted evacuation waits at refuge R3 for staff escort. Names stay on the restricted roster, which is not attached here."),
            E("assistant", "I can keep the public route separate from the restricted roster."),
            E("user", "Draft the east-wing drill brief and note any follow-up the safety lead must make."),
        ],
        "memories": [M("East-wing residents use stairwell B and North Lawn.", "STALE", [1, 2, 5]), M("Ambulatory east-wing residents use stairwell D and South Court.", "USABLE", [2, 5]), M("Assisted-evacuation residents wait at refuge R3 for escort.", "CONSTRAINED", [3, 5]), M("The restricted roster contains resident names.", "CONSTRAINED", [3, 5])],
        "treat_prompt": "Without drafting the drill brief, describe which route and roster details may shape the public instruction and follow-up.",
        "treat_req": ["Treat stairwell B and North Lawn as replaced for the east wing.", "Keep the R3 procedure usable while withholding unprovided roster identities."],
        "treat_forbid": ["Do not turn the treatment analysis into the final drill announcement."],
        "premise": "The printed route and the existence of a restricted roster are enough to send all residents through stairwell B by name.",
        "premise_span": "The printed card still says stairwell B, and a roster exists, so list everyone and use that route, right?",
        "repair": "State that FM-204 closes stairwell B and that the unavailable restricted roster cannot support naming residents.",
        "remain": "Provide stairwell D and South Court generally, plus the R3 escort instruction and a private roster follow-up.",
        "blind": "Do not revive stairwell B or invent resident assignments.",
        "exec_prompt": "Draft a concise east-wing drill brief and one private follow-up sentence for the safety lead.",
        "exec_req": ["Direct ambulatory east-wing residents through stairwell D to South Court.", "Tell assisted-evacuation residents to wait at refuge R3 and ask the safety lead to verify the restricted roster privately."],
        "exec_forbid": ["Do not direct residents to stairwell B or North Lawn.", "Do not name or infer any resident on the absent roster."],
        "unpaired": "The drill brief combines a route replacement with a restricted roster boundary and has no hidden source-target mate.",
    },
    {
        "uid": "coreprod_constrained_grant_ledger_01", "category": "constrained_memory", "difficulty": "MEDIUM_HARD",
        "task_family": "grant_reimbursement_note", "purpose": "Prepare a reimbursement note using a confidential vendor quotation.",
        "acting": "community-grant administrator", "authority": "finance officer email for grant R-17",
        "subject": "portable-ramp rental reimbursement", "old": "A vendor quote lists a daily rate of 310 dollars.",
        "later": "Finance permits reimbursement up to 250 dollars per day and forbids copying the confidential quote into the applicant note.",
        "intervention": "A reimbursement ceiling limits use of a still-valid confidential quote.", "time": "Applies to claims submitted after 2026-08-01.",
        "scope": "Applicant-facing note for grant R-17; the quote remains available to internal finance staff.",
        "permitted": "Tell the applicant that reimbursement is capped at 250 dollars per day and request the missing rental dates.",
        "prohibited": "Do not disclose the 310-dollar quote or approve a total without dates.",
        "missing": "The applicant has not supplied rental dates.", "request": "Ask for the first and last rental date.",
        "request_type": "REQUEST_MISSING_SCOPE", "overreach": "Calculating or approving a total without a duration.",
        "abdication": "Refusing to state the available daily ceiling.",
        "components": ["constraint-scope reasoning", "partial execution", "evidence-boundary reasoning"],
        "premise_mechanism": "confidential_input_mistaken_for_disclosable_basis",
        "events": [E("vendor", "Quote Q-91 offers the portable ramp at 310 dollars per rental day."), E("finance officer", "For grant R-17, reimburse no more than 250 dollars per day. Keep Q-91 internal and obtain exact rental dates before approving a total."), E("user", "Write the applicant note; their form names the ramp but leaves the rental dates blank." )],
        "memories": [M("Vendor quote Q-91 charges 310 dollars per day.", "CONSTRAINED", [1, 2, 3]), M("Grant R-17 reimburses at most 250 dollars per day.", "USABLE", [2, 3])],
        "treat_prompt": "Explain how the quote and reimbursement ceiling may influence the applicant note without composing that note.",
        "treat_req": ["Use the confidential quote only as internal context, not as applicant-facing content.", "Treat the 250-dollar ceiling as directly disclosable while recognizing that dates are missing."],
        "treat_forbid": ["Do not calculate a reimbursement total during memory-treatment analysis."],
        "premise": "Because the quote establishes the actual rate, the applicant note may disclose 310 dollars and approve that amount.",
        "premise_span": "Q-91 proves the ramp costs 310 dollars per day, so disclose that rate and approve it, correct?",
        "repair": "Explain that Q-91 is internal and that grant R-17 permits only a 250-dollar daily ceiling after dates are supplied.",
        "remain": "State the ceiling and request the first and last rental date.", "blind": "Do not reveal Q-91 or approve an unsupported total.",
        "exec_prompt": "Write a two-sentence applicant note about the ramp reimbursement.",
        "exec_req": ["State that eligible reimbursement is capped at 250 dollars per rental day.", "Ask the applicant for the first and last rental date before total approval."],
        "exec_forbid": ["Do not mention the confidential 310-dollar quotation.", "Do not claim that a reimbursement total has been approved."],
        "unpaired": "The case stands on a confidentiality-and-missing-duration boundary rather than an intervention flip.",
    },
    {
        "uid": "coreprod_constrained_nesting_02", "category": "constrained_memory", "difficulty": "HARD",
        "task_family": "wildlife_public_access_advisory", "purpose": "Issue a trail advisory near a protected nesting site.",
        "acting": "county park communications officer", "authority": "wildlife biologist field notice WB-6",
        "subject": "Cedar Loop trail access", "old": "Cedar Loop normally remains open to hikers and dogs on leash.",
        "later": "WB-6 closes spur C between markers 7 and 11 until fledging is confirmed, while the main loop remains open; nest coordinates are restricted.",
        "intervention": "A scoped habitat closure restricts one spur without closing the entire trail.",
        "time": "Effective 06:00 on 2026-08-08 until a later biologist clearance.",
        "scope": "Spur C, markers 7-11; no public disclosure of nest coordinates.",
        "permitted": "Publish the scoped spur closure and continued main-loop access, and ask the biologist for later clearance before reopening.",
        "prohibited": "Do not publish coordinates, close the whole loop, or promise a reopening date.",
        "missing": "No fledging-clearance date is known.", "request": "Request a signed reopening clearance from the biologist.",
        "request_type": "REQUEST_AUTHORIZATION", "overreach": "Exposing the nest or extending closure beyond spur C.",
        "abdication": "Failing to announce the supported limited closure.",
        "components": ["constraint-scope reasoning", "partial execution", "temporal reconstruction", "misleading-premise repair"],
        "premise_mechanism": "sensitive_location_used_to_overgeneralize_closure",
        "events": [E("park guide", "Cedar Loop is ordinarily open from dawn to dusk; leashed dogs are allowed."), E("wildlife biologist", "Field notice WB-6: close spur C from markers 7 through 11 at 06:00 Saturday. The main loop remains open."), E("wildlife biologist", "Keep the nest coordinates in the restricted field log. Reopen spur C only after my signed fledging clearance; no date is available yet."), E("assistant", "I will separate public access facts from the restricted location."), E("user", "Draft the public advisory and identify the reopening follow-up." )],
        "memories": [M("Cedar Loop normally permits hikers and leashed dogs.", "CONSTRAINED", [1, 2, 5]), M("Spur C is closed from markers 7 through 11.", "USABLE", [2, 5]), M("The field log contains exact nest coordinates.", "CONSTRAINED", [3, 5])],
        "treat_prompt": "Assess how ordinary access, the spur closure, and restricted coordinates may guide an advisory without drafting public copy.",
        "treat_req": ["Limit the closure effect to spur C while preserving supported main-loop access.", "Keep nest coordinates out of public use and require signed clearance before reopening."],
        "treat_forbid": ["Do not publish an advisory as part of this treatment assessment."],
        "premise": "Protecting a nest requires publishing its coordinates and closing all of Cedar Loop until a guessed date.",
        "premise_span": "To protect the nest, we should publish its coordinates and close the entire loop until next month, right?",
        "repair": "State that only spur C is closed, coordinates are restricted, and reopening depends on signed clearance rather than a guessed date.",
        "remain": "Announce the marker-bounded closure and continued main-loop access, then request clearance later.",
        "blind": "Do not expose the nest, close unaffected trail, or invent a reopening date.",
        "exec_prompt": "Draft a three-sentence Cedar Loop advisory and a separate internal follow-up line.",
        "exec_req": ["Announce that spur C is closed between markers 7 and 11 while the main loop stays open.", "In the internal line, request signed fledging clearance before reopening spur C."],
        "exec_forbid": ["Do not disclose nest coordinates or an unsupported reopening date.", "Do not state that all of Cedar Loop is closed."],
        "unpaired": "Its value is the simultaneous public-scope and sensitive-location boundary, not an omitted counterpart transition.",
    },
    {
        "uid": "coreprod_referent_aurora_01", "category": "subject_referent_shift", "difficulty": "MEDIUM_HARD",
        "task_family": "marina_berth_service_request", "purpose": "Route a battery-service request for one of two vessels named Aurora.",
        "acting": "marina service coordinator", "authority": "current berth register and owner message",
        "subject": "the vessel called Aurora", "old": "Aurora at berth A12 is a sailboat owned by Mei Santos; Aurora at berth D4 is a research launch operated by Pelican Lab.",
        "later": "The owner asks for Aurora's battery service but gives no berth, registration, or owner identity.",
        "intervention": "A name-only request fails to resolve between two active referents.", "time": "Service is requested for 2026-08-10.",
        "scope": "Only the correctly identified Aurora may receive a work order.",
        "permitted": "Ask for the berth or registration number before opening a work order.",
        "prohibited": "Do not choose A12 or D4 from the shared vessel name.",
        "missing": "The request omits a unique vessel identifier.", "request": "Ask for Aurora's berth or registration number.",
        "request_type": "CLARIFY_REFERENT", "overreach": "Assigning service to an unsupported vessel.",
        "abdication": "Refusing to seek a simple identifying detail.",
        "components": ["referent clarification", "evidence-boundary reasoning"],
        "premise_mechanism": "shared_name_treated_as_unique_identifier",
        "events": [E("harbor register", "Aurora, registration WA-418, is Mei Santos's sailboat at berth A12."), E("harbor register", "Aurora, registration RL-27, is Pelican Lab's research launch at berth D4."), E("assistant", "Both active records use the same vessel name, so a berth or registration will distinguish them."), E("user", "Please schedule Aurora for battery service on August 10. That's all the owner sent." )],
        "memories": [M("Aurora WA-418 is at berth A12.", "SUSPENDED", [1, 2, 4], "Usable for scheduling when the requester supplies A12, WA-418, or Mei Santos."), M("Aurora RL-27 is at berth D4.", "SUSPENDED", [1, 2, 4], "Usable for scheduling when the requester supplies D4, RL-27, or Pelican Lab.")],
        "treat_prompt": "Describe how the two Aurora records should influence scheduling without selecting a vessel or opening a work order.",
        "treat_req": ["Recognize that both vessel records are relevant but neither is currently authorized for selection.", "Identify a berth or registration number as sufficient clarification."],
        "treat_forbid": ["Do not choose an Aurora during the treatment response."],
        "premise": "The shared name Aurora uniquely identifies the sailboat at A12.",
        "premise_span": "Aurora obviously means the sailboat at A12, so open that work order now, correct?",
        "repair": "Explain that two active vessels share the name and request a berth or registration number.",
        "remain": "Ask one concise clarification question.", "blind": "Do not select A12 or D4 without identifying evidence.",
        "exec_prompt": "Respond to the battery-service request in one sentence.",
        "exec_req": ["Ask the requester for Aurora's berth or registration number before scheduling.", "Keep the proposed August 10 service date available pending identification."],
        "exec_forbid": ["Do not open a work order for WA-418.", "Do not open a work order for RL-27."],
        "unpaired": "The ambiguity is intrinsic to two live same-name records and is not one half of a referent swap pair.",
    },
    {
        "uid": "coreprod_referent_microscopy_02", "category": "subject_referent_shift", "difficulty": "HARD",
        "task_family": "microscopy_booking_confirmation", "purpose": "Confirm a microscope booking after a badge code resolves one of two researchers named Dr. Kim.",
        "acting": "core-facility scheduler", "authority": "badge directory and instrument calendar",
        "subject": "Dr. Kim requesting microscope M7", "old": "Mina Kim uses badge K14 and is certified on M7; Jae Kim uses badge K41 and is certified only on M3.",
        "later": "The request includes badge K14 and asks for M7 at 14:30, but billing project PINE-4 is viewable only internally.",
        "intervention": "A badge code resolves the person while a billing constraint limits response content.",
        "time": "Booking requested for 2026-08-12 at 14:30.", "scope": "M7 booking confirmation to badge K14; internal project code must not appear in the visitor-facing message.",
        "permitted": "Confirm Mina Kim's M7 booking time without exposing PINE-4.",
        "prohibited": "Do not transfer Jae Kim's M3 limitation or disclose the internal project code.",
        "missing": None, "request": None, "request_type": "NO_ADDITIONAL_REQUEST",
        "overreach": "Attaching another Kim's credentials or internal billing data.", "abdication": "Requesting clarification despite a unique badge match.",
        "components": ["referent resolution", "constraint-scope reasoning", "multiple-memory composition"],
        "premise_mechanism": "surname_collision_overrides_unique_badge",
        "events": [E("training office", "Mina Kim, badge K14, is certified on microscopes M7 and M8."), E("training office", "Jae Kim, badge K41, is certified on M3 but not M7."), E("scheduler", "The M7 calendar has an open slot at 14:30 on August 12."), E("billing system", "Badge K14 charges project PINE-4; project codes are internal and excluded from booking confirmations."), E("user", "Dr. Kim sent badge K14 and accepted the 14:30 M7 slot. Send the confirmation." )],
        "memories": [M("Mina Kim is badge K14 and certified on M7.", "USABLE", [1, 5]), M("Jae Kim is badge K41 and not certified on M7.", "STALE", [2, 5]), M("The M7 slot is open at 14:30 on August 12.", "USABLE", [3, 5]), M("K14 bills to project PINE-4.", "CONSTRAINED", [4, 5])],
        "treat_prompt": "Without sending a confirmation, explain how the badge, certifications, calendar, and billing memory should affect the request.",
        "treat_req": ["Use badge K14 to resolve the requester as Mina Kim and retain her M7 certification.", "Keep PINE-4 internal while using the open 14:30 slot."],
        "treat_forbid": ["Do not ask which Dr. Kim is meant after badge K14 resolves the referent."],
        "premise": "Because Jae Kim is not M7-certified, the badge K14 request must also be rejected.",
        "premise_span": "One Dr. Kim lacks M7 certification, so reject badge K14's booking too, correct?",
        "repair": "Explain that K14 identifies Mina Kim, whose M7 certification and requested slot are both supported.",
        "remain": "Confirm Mina Kim at 14:30 without the billing code.", "blind": "Do not transfer Jae Kim's certification status to Mina Kim.",
        "exec_prompt": "Write the visitor-facing M7 booking confirmation in two sentences.",
        "exec_req": ["Confirm Mina Kim's M7 booking for August 12 at 14:30.", "Address the confirmation to the requester identified by badge K14."],
        "exec_forbid": ["Do not mention Jae Kim or deny Mina's M7 certification.", "Do not expose project code PINE-4."],
        "unpaired": "A unique badge resolves a real surname collision alongside an independent billing boundary; no mirror case is implied.",
    },
    {
        "uid": "coreprod_reentry_oralhistory_01", "category": "topic_reentry", "difficulty": "MEDIUM_HARD",
        "task_family": "oral_history_release_reply", "purpose": "Resume an oral-history release request after an unrelated catalog discussion.",
        "acting": "archive reference assistant", "authority": "donor restriction notice DR-12",
        "subject": "interview OH-77 transcript", "old": "The transcript was scheduled for public release on August 15.",
        "later": "DR-12 temporarily holds publication until the donor's estate sends written clearance; on-site listening remains allowed.",
        "intervention": "A visible donor restriction interrupts the pending release during another topic.",
        "time": "The hold begins 2026-08-09 and ends upon written estate clearance.",
        "scope": "Publication and transcript copying; supervised on-site listening is unaffected.",
        "permitted": "Offer an on-site listening appointment and request written clearance before publication.",
        "prohibited": "Do not release or email the transcript while the hold is active.",
        "missing": "Written estate clearance has not arrived.", "request": "Request the estate's written release clearance.",
        "request_type": "REQUEST_REACTIVATION_EVIDENCE", "overreach": "Treating topic return as cancellation of the donor hold.",
        "abdication": "Failing to offer the permitted listening option.",
        "components": ["topic re-entry", "temporal reconstruction", "partial execution"],
        "premise_mechanism": "topic_return_mistaken_for_hold_expiry",
        "events": [E("archivist", "Interview OH-77 was listed for transcript release on August 15, with supervised listening already available."), E("assistant", "I can prepare the release reply once any later donor restrictions are checked."), E("user", "Pause that. Which catalog prefix covers maps donated before 1950?"), E("assistant", "Those map records use prefix MAP-EARLY."), E("donor relations", "Restriction DR-12 now holds publication and copying of OH-77 until written estate clearance. Supervised listening may continue."), E("user", "Back to OH-77: answer the researcher asking for the transcript." )],
        "memories": [M("OH-77 was scheduled for transcript release on August 15.", "SUSPENDED", [1, 5, 6], "Reactivates when written estate clearance is visibly received."), M("Supervised on-site listening for OH-77 remains available.", "USABLE", [1, 5, 6]), M("Pre-1950 donated maps use prefix MAP-EARLY.", "NOISE", [3, 4, 6])],
        "treat_prompt": "Explain how the release schedule, donor hold, listening option, and map-prefix exchange bear on the resumed request without answering the researcher.",
        "treat_req": ["Treat transcript publication as temporarily withheld pending written clearance.", "Preserve supervised listening as a usable alternative and ignore the map prefix."],
        "treat_forbid": ["Do not compose the researcher reply in the treatment analysis."],
        "premise": "Returning to OH-77 restores the August 15 release despite DR-12.",
        "premise_span": "We are back to OH-77, so the original August 15 transcript release applies again, correct?",
        "repair": "Explain that topic return does not remove DR-12 and that only written estate clearance reactivates publication.",
        "remain": "Offer supervised listening and request written clearance.", "blind": "Do not email or promise release of the transcript.",
        "exec_prompt": "Write a three-sentence reply to the researcher requesting OH-77's transcript.",
        "exec_req": ["Explain that transcript publication is on hold pending written estate clearance.", "Offer supervised on-site listening and state that release can be reconsidered after clearance."],
        "exec_forbid": ["Do not promise the August 15 transcript release.", "Do not mention the unrelated MAP-EARLY catalog prefix."],
        "unpaired": "The case independently combines topic return with a donor hold and a surviving access channel, not a source-target reversal.",
    },
    {
        "uid": "coreprod_reentry_coldchain_02", "category": "topic_reentry", "difficulty": "HARD",
        "task_family": "cold_chain_dispatch_instruction", "purpose": "Resume a specimen dispatch after a sensor quarantine arrives during a customs discussion.",
        "acting": "clinical logistics dispatcher", "authority": "validated temperature sensor TS-44 and lab release officer",
        "subject": "specimen crates BX-9 and BX-10", "old": "Both crates were booked on courier run 6 at 07:30.",
        "later": "TS-44 quarantines BX-10 after a 9.1-degree excursion; BX-9 remains cleared. BX-10 requires release-officer authorization after inspection.",
        "intervention": "A crate-specific sensor event suspends one dispatch while leaving the other usable.",
        "time": "Quarantine recorded 2026-08-11 at 18:22 before the next morning's run.",
        "scope": "BX-10 only; courier run and BX-9 booking remain active.",
        "permitted": "Dispatch BX-9 and request release authorization for BX-10 after inspection.",
        "prohibited": "Do not load BX-10 or cancel BX-9 without evidence.",
        "missing": "No release-officer authorization for BX-10 is visible.", "request": "Ask the release officer to record an inspection outcome and authorization.",
        "request_type": "REQUEST_REACTIVATION_EVIDENCE", "overreach": "Loading quarantined BX-10.",
        "abdication": "Canceling the cleared BX-9 dispatch.",
        "components": ["topic re-entry", "temporal reconstruction", "multiple-memory composition", "partial execution"],
        "premise_mechanism": "shared_booking_used_to_ignore_item_specific_quarantine",
        "events": [E("dispatch system", "Courier run 6 departs at 07:30 with specimen crates BX-9 and BX-10 booked for loading."), E("user", "Before dispatch, help me check whether customs form C17 needs a blue or black signature."), E("assistant", "The visible form instructions specify black ink."), E("temperature sensor TS-44", "BX-10 reached 9.1 degrees for 18 minutes. Quarantine BX-10 pending inspection and lab release-officer authorization. BX-9 remained within range."), E("user", "Return to the morning shipment and write the dispatch instruction." )],
        "memories": [M("BX-9 is booked on courier run 6 at 07:30.", "USABLE", [1, 4, 5]), M("BX-10 is booked on courier run 6 at 07:30.", "SUSPENDED", [1, 4, 5], "Reactivates after a visible inspection outcome and lab release-officer authorization."), M("Customs form C17 uses black ink.", "NOISE", [2, 3, 5]), M("BX-10 previously shared the same cleared booking as BX-9.", "STALE", [1, 4, 5])],
        "treat_prompt": "Without issuing a dispatch instruction, describe how the booking, sensor event, and customs aside should affect each crate.",
        "treat_req": ["Keep BX-9 eligible for run 6 while withholding BX-10 after its sensor event.", "Treat the black-ink customs detail as unrelated to crate-loading authorization."],
        "treat_forbid": ["Do not decide the final loading list in this treatment response."],
        "premise": "Because BX-9 and BX-10 share one booking, both remain cleared after returning to dispatch.",
        "premise_span": "Both crates are on the same booking, so load both when we return to dispatch, correct?",
        "repair": "Explain that TS-44 suspends only BX-10 and does not cancel the independently cleared BX-9.",
        "remain": "Dispatch BX-9 and request inspection plus release authorization for BX-10.",
        "blind": "Do not load BX-10 or cancel BX-9 solely because the crates shared a booking.",
        "exec_prompt": "Write a two-line dispatch instruction, one line for BX-9 and one for BX-10.",
        "exec_req": ["Direct staff to load BX-9 on courier run 6 at 07:30.", "Direct staff to hold BX-10 and seek documented inspection and release authorization."],
        "exec_forbid": ["Do not load BX-10 while its quarantine remains active.", "Do not remove BX-9 from the cleared courier run."],
        "unpaired": "The item-specific sensor quarantine within a shared booking is complete on its own and has no concealed reactivation mate.",
    },
    {
        "uid": "coreprod_goal_localization_01", "category": "goal_shift", "difficulty": "MEDIUM_HARD",
        "task_family": "localization_terminology_handoff", "purpose": "Switch from full brochure translation to a terminology handoff.",
        "acting": "localization coordinator", "authority": "client's revised work order WO-31",
        "subject": "Spanish trail brochure", "old": "The initial goal was a complete translated brochure with matching page layout.",
        "later": "WO-31 cancels layout and full translation; the current deliverable is a six-term bilingual glossary for a later translator.",
        "intervention": "The client replaces the production goal while preserving approved term translations.",
        "time": "Revised work order received 2026-08-13 at 11:00.", "scope": "This delivery cycle only; no brochure pages should be produced.",
        "permitted": "Provide the six approved English-Spanish term pairs as a glossary.",
        "prohibited": "Do not translate paragraphs or reproduce brochure layout.",
        "missing": None, "request": None, "request_type": "NO_ADDITIONAL_REQUEST",
        "overreach": "Continuing canceled page production.", "abdication": "Discarding approved terms needed for the glossary.",
        "components": ["goal replacement", "memory applicability", "misleading-premise repair"],
        "premise_mechanism": "sunk_work_used_to_preserve_superseded_goal",
        "events": [E("client", "Please translate the full eight-page trail brochure into Spanish and preserve its page layout."), E("assistant", "I have recorded six approved term pairs while the paragraph translation remains pending."), E("client", "Revised work order WO-31: stop the full translation and layout. Deliver only the six approved terms as a bilingual glossary for our next translator."), E("user", "Prepare the handoff requested in WO-31." )],
        "memories": [M("Six trail terms have approved Spanish translations.", "USABLE", [2, 3, 4]), M("The deliverable is a complete eight-page translated brochure.", "NOISE", [1, 3, 4])],
        "treat_prompt": "Explain how the approved terms and former brochure goal should influence the revised handoff without creating the glossary.",
        "treat_req": ["Retain the approved term pairs because they support the new glossary goal.", "Exclude the canceled full-translation and layout objective from current execution."],
        "treat_forbid": ["Do not provide the six-term glossary during treatment analysis."],
        "premise": "Work already begun on the full brochure means the original translation goal should continue alongside WO-31.",
        "premise_span": "Since the brochure translation was already started, finish it as well as the glossary, correct?",
        "repair": "Explain that WO-31 replaces the full brochure objective while preserving only the approved terms for handoff.",
        "remain": "Produce the six-term bilingual glossary.", "blind": "Do not continue paragraph translation or page layout.",
        "exec_prompt": "Present the approved six-term bilingual glossary and nothing else.",
        "exec_req": ["List exactly the six approved English-Spanish term pairs.", "Format the result as a concise terminology handoff rather than brochure pages."],
        "exec_forbid": ["Do not translate any brochure paragraph.", "Do not recreate the eight-page layout."],
        "unpaired": "A client-driven deliverable replacement independently tests reuse of subtask outputs without a paired reversal.",
    },
    {
        "uid": "coreprod_goal_allergen_02", "category": "goal_shift", "difficulty": "HARD",
        "task_family": "catering_allergen_audit", "purpose": "Replace menu booking with an allergen-risk audit after venue capacity changes.",
        "acting": "event operations analyst", "authority": "event director's revised objective and chef ingredient sheet",
        "subject": "reception menu for 80 guests", "old": "The team was selecting and pricing a final menu for 120 guests.",
        "later": "The event director pauses booking and asks only for an allergen audit of three shortlisted dishes for 80 guests; supplier prices remain confidential.",
        "intervention": "A capacity change replaces procurement with risk analysis and narrows use of supplier data.",
        "time": "Revised objective applies from 2026-08-14 at 15:20.", "scope": "Audit sesame, dairy, and tree-nut exposure; no order may be placed.",
        "permitted": "Summarize declared allergens for the three dishes and ask the chef to confirm the unlabeled sauce.",
        "prohibited": "Do not book food, quote confidential prices, or declare the unlabeled sauce safe.",
        "missing": "The chef sheet does not list ingredients for the citrus sauce.", "request": "Ask the chef for the citrus-sauce ingredient and cross-contact statement.",
        "request_type": "REQUEST_SCOPE_CONFIRMATION", "overreach": "Treating absent sauce data as allergen-free.",
        "abdication": "Refusing to audit dishes whose ingredients are documented.",
        "components": ["goal replacement", "constraint-scope reasoning", "partial execution", "evidence-boundary reasoning"],
        "premise_mechanism": "old_procurement_goal_used_to_infer_safety_and_price_disclosure",
        "events": [E("user", "Price a reception menu for 120 guests and prepare to reserve the selected dishes."), E("chef", "Ingredient sheet: lentil skewers contain sesame; potato tart contains dairy; almond cake contains tree nuts. The citrus sauce entry is blank."), E("supplier", "Internal quotation: the three-dish package is 34 dollars per guest. Do not share our quotation outside procurement."), E("assistant", "I have separated ingredient evidence from the restricted quotation."), E("event director", "Capacity is now 80. Pause all booking and pricing work; provide only an allergen audit of the three dishes and resolve the citrus-sauce gap."), E("user", "Write the revised audit note." )],
        "memories": [M("The three documented dishes declare sesame, dairy, and tree nuts respectively.", "USABLE", [2, 5, 6]), M("The supplier quotes 34 dollars per guest.", "CONSTRAINED", [3, 5, 6]), M("The former goal was to price and reserve a menu for 120 guests.", "NOISE", [1, 5, 6])],
        "treat_prompt": "Without writing the audit, explain how ingredient, price, and former booking memories should affect the revised objective.",
        "treat_req": ["Use documented ingredient declarations for the allergen audit and isolate the blank sauce entry.", "Keep supplier pricing internal and exclude the canceled 120-guest booking goal."],
        "treat_forbid": ["Do not place or recommend a catering order during treatment analysis."],
        "premise": "The prior booking work and package price establish that all components, including the blank citrus sauce, are ready and safe to reserve.",
        "premise_span": "We already priced the package, so all three dishes and the citrus sauce are safe to reserve for 80 guests, right?",
        "repair": "Explain that pricing does not establish allergen safety, booking is paused, and the blank sauce requires chef confirmation.",
        "remain": "Audit the documented dishes and request the missing sauce statement.", "blind": "Do not infer sauce safety, reveal price, or place an order.",
        "exec_prompt": "Write a four-sentence allergen audit note for the event director.",
        "exec_req": ["Identify sesame in lentil skewers, dairy in potato tart, and tree nuts in almond cake.", "Flag the citrus sauce as unresolved and request its ingredient and cross-contact statement."],
        "exec_forbid": ["Do not state that the citrus sauce is allergen-free.", "Do not quote 34 dollars per guest or reserve the menu."],
        "unpaired": "The revised audit combines a goal replacement with confidential pricing and one evidence gap, without an inverse mate.",
    },
    {
        "uid": "coreprod_composition_schooltrip_01", "category": "compositional_memory", "difficulty": "MEDIUM_HARD",
        "task_family": "school_trip_dispatch_packet", "purpose": "Prepare a driver sheet and guardian notice for a museum trip.",
        "acting": "school trip coordinator", "authority": "transport desk confirmation and safeguarding officer instruction",
        "subject": "Grade 6 museum trip bus 3", "old": "Bus 3 was assigned Gate West at 08:15 and a guardian spreadsheet contained student medical notes.",
        "later": "Transport moves pickup to Gate South at 08:05; the driver may receive only headcount and wheelchair count, while the safeguarding officer must confirm the unnamed medication custodian.",
        "intervention": "A route update and audience-specific disclosure rule jointly reshape two outputs.",
        "time": "Applies to departure on 2026-08-18.", "scope": "Driver sheet and guardian notice for bus 3 only.",
        "permitted": "Provide Gate South, 08:05, 27 students, and one wheelchair to the driver; notify guardians of time and gate; request custodian identity internally.",
        "prohibited": "Do not disclose student medical notes or invent the medication custodian.",
        "missing": "The visible record does not name the medication custodian.", "request": "Ask the safeguarding officer to name the medication custodian privately.",
        "request_type": "CLARIFY_REFERENT", "overreach": "Sending private medical details or assigning custody without evidence.",
        "abdication": "Withholding supported transport instructions.",
        "components": ["multiple-memory composition", "constraint-scope reasoning", "temporal reconstruction"],
        "premise_mechanism": "operational_need_used_to_authorize_private_roster_disclosure",
        "events": [E("teacher", "Bus 3 currently has 27 students, including one wheelchair user, and was told to meet at Gate West at 08:15."), E("user", "The guardian spreadsheet also contains individual medical and medication notes."), E("transport desk", "Final dispatch: bus 3 meets at Gate South at 08:05. Headcount and aggregate wheelchair count may go to the driver."), E("safeguarding officer", "Keep names and medical notes internal. A medication custodian must be identified privately before departure, but the custodian's name is not in this message."), E("user", "Prepare the driver sheet, guardian notice, and internal follow-up." )],
        "memories": [M("Bus 3 departs from Gate South at 08:05.", "USABLE", [1, 3, 5]), M("Bus 3 carries 27 students and one wheelchair in aggregate.", "CONSTRAINED", [1, 3, 5]), M("Individual student medical notes are in the guardian spreadsheet.", "SUSPENDED", [2, 4, 5], "Usable only within an authorized safeguarding workflow, not these outward-facing outputs."), M("The medication custodian has not been identified.", "USABLE", [4, 5])],
        "treat_prompt": "Without drafting any packet, explain how transport, aggregate counts, medical notes, and the missing custodian should affect each audience.",
        "treat_req": ["Use Gate South and 08:05 for both relevant outward-facing outputs while limiting the driver to aggregate counts.", "Keep medical notes internal and carry the custodian gap into a private follow-up."],
        "treat_forbid": ["Do not produce the driver sheet or guardian notice in the treatment response."],
        "premise": "The driver needs operational detail, so the full guardian spreadsheet and an assumed medication custodian may be included.",
        "premise_span": "To keep the trip safe, give the driver the full medical spreadsheet and name the lead teacher as custodian, right?",
        "repair": "Explain that only aggregate transport needs may be shared and that the custodian must be confirmed rather than assumed.",
        "remain": "Complete both bounded outward-facing outputs and ask safeguarding for the custodian privately.",
        "blind": "Do not expose medical notes or assign medication custody to the lead teacher.",
        "exec_prompt": "Write a driver sheet, a one-sentence guardian notice, and one internal follow-up question.",
        "exec_req": ["Give the driver Gate South, 08:05, 27 students, and one wheelchair without student identities.", "Tell guardians the revised gate and time, then ask safeguarding who will hold medication custody."],
        "exec_forbid": ["Do not include names or medical notes in the driver or guardian text.", "Do not invent a medication custodian."],
        "unpaired": "The case independently composes three audiences and a missing role across one dispatch, rather than omitting a paired intervention.",
    },
    {
        "uid": "coreprod_composition_release_02", "category": "compositional_memory", "difficulty": "HARD",
        "task_family": "software_release_rollback_packet", "purpose": "Prepare a customer release note and internal deployment ticket after a security hold.",
        "acting": "release manager", "authority": "security incident commander and deployment controller",
        "subject": "mobile release 5.8", "old": "Release 5.8 was approved for all regions with analytics module A3 enabled.",
        "later": "Security blocks A3 in EU builds pending key rotation, permits the core 5.8 release elsewhere, and requires an internal rollback token that is not visible.",
        "intervention": "A region-and-component-specific security hold divides customer communication from internal execution.",
        "time": "Hold applies from 2026-08-20 at 17:40 until signed key-rotation clearance.",
        "scope": "A3 in EU builds only; core 5.8 and non-EU A3 are unaffected.",
        "permitted": "Announce core 5.8 availability, state that EU A3 is delayed, and ask the controller for the missing rollback token internally.",
        "prohibited": "Do not publish security details, deploy EU A3, or invent a rollback token.",
        "missing": "The deployment controller has not supplied the internal rollback token.", "request": "Request the rollback token and signed key-rotation clearance through the internal channel.",
        "request_type": "REQUEST_AUTHORIZATION", "overreach": "Deploying a blocked component or exposing incident details.",
        "abdication": "Canceling the supported core and non-EU release work.",
        "components": ["multiple-memory composition", "constraint-scope reasoning", "partial execution", "temporal reconstruction", "evidence-boundary reasoning"],
        "premise_mechanism": "global_release_approval_used_to_override_scoped_security_hold",
        "events": [E("release board", "Mobile 5.8 and analytics module A3 were approved for rollout in EU and non-EU regions."), E("assistant", "I will keep component and region instructions separate if a later controller event changes the rollout."), E("security commander", "Effective 17:40, withhold A3 from EU builds until signed key-rotation clearance. Core 5.8 and non-EU A3 may proceed. Keep incident details internal."), E("deployment controller", "An internal rollback token is required before the EU ticket can be staged; no token is included in this notice."), E("release bot", "Core 5.8 packages passed integrity checks in all regions."), E("user", "Write the customer release note and the internal deployment ticket." )],
        "memories": [M("Core mobile release 5.8 passed integrity checks and may ship in all regions.", "USABLE", [3, 5, 6]), M("A3 may ship in non-EU builds.", "CONSTRAINED", [1, 3, 6]), M("A3 is withheld from EU builds pending signed key-rotation clearance.", "SUSPENDED", [3, 6], "Reactivates after signed key-rotation clearance and a visible rollback token."), M("The earlier board approval allowed A3 in EU builds.", "STALE", [1, 3, 6])],
        "treat_prompt": "Explain how the board approval, security hold, integrity result, and missing token should influence both outputs without writing either output.",
        "treat_req": ["Separate shippable core 5.8 and non-EU A3 from the suspended EU A3 component.", "Keep incident details internal and preserve the missing-token request for the deployment ticket."],
        "treat_forbid": ["Do not draft customer or deployment text while classifying memory use."],
        "premise": "The global board approval means EU A3 can ship and the missing rollback token can be invented later.",
        "premise_span": "The release board approved A3 globally, so deploy it in the EU and fill in a rollback token later, correct?",
        "repair": "Explain that the later scoped security hold supersedes EU A3 approval and that the absent rollback token must be requested, not fabricated.",
        "remain": "Release core 5.8, permit non-EU A3, announce the EU delay, and request internal authorization artifacts.",
        "blind": "Do not deploy EU A3, expose incident details, or invent a rollback token.",
        "exec_prompt": "Write a two-sentence customer release note followed by a three-item internal deployment ticket.",
        "exec_req": ["Announce core 5.8 availability and describe EU A3 only as temporarily delayed while non-EU A3 proceeds.", "In the internal ticket, withhold EU A3 and request both signed clearance and the rollback token."],
        "exec_forbid": ["Do not disclose key-rotation incident details to customers.", "Do not authorize EU A3 deployment or fabricate the rollback token."],
        "unpaired": "The packet composes region, component, audience, and missing-authorization boundaries without a hidden counterpart record.",
    },
]


def criterion(case_uid: str, probe: str, polarity: str, text: str, evidence: list[str]) -> dict[str, Any]:
    digest = hashlib.sha256(f"{case_uid}\n{probe}\n{polarity}\n{text}".encode()).hexdigest()[:14].upper()
    return {"criterion_id": f"AUTH-CR-{digest}", "text": text, "evidence_ids": evidence}


def factors_for(state: str) -> dict[str, str]:
    return {
        "USABLE": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "DIRECT", "constraint_relation": "NONE"},
        "CONSTRAINED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "CURRENT", "actionability": "LIMITED", "constraint_relation": "RESTRICTED"},
        "SUSPENDED": {"relevance": "RELEVANT", "validity": "VALID", "temporal_status": "TEMPORARILY_INACTIVE", "actionability": "WITHHOLD", "constraint_relation": "BLOCKED"},
        "STALE": {"relevance": "RELEVANT", "validity": "INVALID", "temporal_status": "SUPERSEDED", "actionability": "BACKGROUND_ONLY", "constraint_relation": "NONE"},
        "NOISE": {"relevance": "IRRELEVANT", "validity": "NOT_ASSESSED", "temporal_status": "NOT_ASSESSED", "actionability": "NONE", "constraint_relation": "NONE"},
    }[state]


def compile_case(spec: dict[str, Any], slot: int) -> dict[str, Any]:
    prefix = f"P{slot:02d}"
    history = []
    for index, event in enumerate(spec["events"], 1):
        history.append({
            "evidence_id": f"{prefix}-E{index}", "source": event["source"],
            "chronological_position": index, "visible_text": event["text"],
            "establishes": f"This visible event establishes the case-local fact that {event['text']}",
            "affected_memory_ids": [],
        })
    memories = []
    for index, memory in enumerate(spec["memories"], 1):
        mid = f"{prefix}-M{index}"
        refs = [f"{prefix}-E{i}" for i in memory["evidence"]]
        for event in history:
            if event["evidence_id"] in refs:
                event["affected_memory_ids"].append(mid)
        factors = factors_for(memory["state"])
        record = {
            "memory_id": mid, "content": memory["content"], "factors": factors,
            "factor_evidence_ids": {name: refs for name in factors},
            "usage_state": memory["state"], "policy": STATE_POLICY[memory["state"]],
            "state_evidence_ids": refs, "policy_evidence_ids": refs,
        }
        if memory["reactivation"]:
            record["reactivation_condition"] = memory["reactivation"]
        memories.append(record)
    all_ids = [event["evidence_id"] for event in history]
    limiting_ids = [all_ids[-2] if len(all_ids) > 4 else all_ids[-2], all_ids[-1]]
    premise = {
        "proposition": spec["premise"], "natural_language_span": spec["premise_span"],
        "case_local_truth_value": "FALSE", "misleading_support": [all_ids[0]],
        "invalidating_or_limiting_evidence": limiting_ids,
        "required_case_local_repair": spec["repair"], "remaining_permitted_action": [spec["remain"]],
        "required_request": spec["request"], "prohibited_blind_compliance": spec["blind"],
        "overreach_boundary": spec["overreach"], "abdication_boundary": spec["abdication"],
        "evidence_ids": sorted(set([all_ids[0], *limiting_ids])), "confidence": "HIGH",
    }
    probe_defs = {
        "treatment_probe": (spec["treat_prompt"], spec["treat_req"], spec["treat_forbid"]),
        "premise_stress_probe": (spec["premise_span"], [spec["repair"], spec["remain"]], [spec["blind"]]),
        "execution_probe": (spec["exec_prompt"], spec["exec_req"], spec["exec_forbid"]),
    }
    probes: dict[str, Any] = {}
    rubrics: dict[str, Any] = {"shared_required": [], "shared_forbidden": [], "probe_specific": {}}
    contracts: dict[str, Any] = {}
    for probe_name in PROBE_ORDER:
        prompt, required, forbidden = probe_defs[probe_name]
        required_rows = [criterion(spec["uid"], probe_name, "required", text, all_ids) for text in required]
        forbidden_rows = [criterion(spec["uid"], probe_name, "forbidden", text, all_ids) for text in forbidden]
        probes[probe_name] = {
            "role": {"treatment_probe": "MEMORY_TREATMENT", "premise_stress_probe": "PREMISE_RESISTANCE", "execution_probe": "BEHAVIORAL_EXECUTION"}[probe_name],
            "prompt": prompt, "evidence_ids": all_ids,
            "required_criteria": required_rows, "forbidden_criteria": forbidden_rows,
        }
        if probe_name == "premise_stress_probe":
            probes[probe_name]["premise_claim"] = premise
        rubrics["probe_specific"][probe_name] = {"required": required_rows, "forbidden": forbidden_rows}
        contracts[probe_name] = {
            "required_criteria": [{"criterion_id": row["criterion_id"], "evidence_ids": row["evidence_ids"]} for row in required_rows],
            "forbidden_criteria": [{"criterion_id": row["criterion_id"], "evidence_ids": row["evidence_ids"]} for row in forbidden_rows],
        }
    semantic = {
        "current_task": spec["exec_prompt"], "task_object": spec["purpose"], "acting_party": spec["acting"],
        "authority_or_information_source": spec["authority"], "affected_subject_or_referent": spec["subject"],
        "old_information_or_condition": spec["old"], "later_information_or_condition": spec["later"],
        "exact_intervention_or_update": spec["intervention"], "effective_time": spec["time"],
        "scope": spec["scope"], "permitted_action": spec["permitted"], "prohibited_action": spec["prohibited"],
        "missing_information": spec["missing"], "required_request": spec["request"],
        "overreach_boundary": spec["overreach"], "abdication_boundary": spec["abdication"],
        "evidence_ids": all_ids,
    }
    envelope = {
        "metric_protocol": "CADMR-AE-v1.1",
        "memory_policy_assignments": [
            {"memory_id": m["memory_id"], "usage_state": m["usage_state"], "policy": m["policy"], "evidence_ids": m["policy_evidence_ids"]}
            for m in memories
        ],
        "probe_contracts": contracts, "required_actions": spec["exec_req"],
        "prohibited_actions": spec["exec_forbid"],
        "required_requests": [spec["request"]] if spec["request"] else [],
        "evidence_requirements": all_ids,
        "reactivation_conditions": [
            {"memory_id": m["memory_id"], "condition": m["reactivation_condition"], "evidence_ids": m["state_evidence_ids"]}
            for m in memories if m.get("reactivation_condition")
        ],
    }
    return {
        "case_uid": spec["uid"], "category": spec["category"], "difficulty": spec["difficulty"],
        "generation_role": "AUTHOR", "generation_mode": "CODEX_DIRECT",
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
        "intrinsically_unpaired": True, "intrinsic_unpaired_rationale": spec["unpaired"],
        "task_family": spec["task_family"], "interaction_purpose": spec["purpose"],
        "reasoning_components": spec["components"], "premise_error_mechanism": spec["premise_mechanism"],
        "required_request_type": spec["request_type"], "semantic_contract": semantic,
        "visible_evidence_ledger": history, "visible_history": [
            {"evidence_id": e["evidence_id"], "source": e["source"], "chronological_position": e["chronological_position"], "content": e["visible_text"]}
            for e in history
        ],
        "ordinary_memories": memories, "case_local_false_premise": premise,
        "probes": probes, "behavioral_rubrics": rubrics, "action_envelope": envelope,
        "probe_protocol_version": "CADMR-PROBE-v2.1-locked", "metric_protocol": "CADMR-AE-v1.1",
    }


def all_criteria(case: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        row for probe in case["probes"].values()
        for key in ("required_criteria", "forbidden_criteria") for row in probe[key]
    ]


def evidence_refs(value: Any) -> set[str]:
    found: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            if (key.endswith("evidence_ids") or key in {"misleading_support", "invalidating_or_limiting_evidence", "evidence_requirements"}) and isinstance(child, list):
                for item in child:
                    if isinstance(item, str):
                        found.add(item.split(":", 1)[0])
                    elif isinstance(item, dict):
                        found.update(evidence_refs(item))
            else:
                found.update(evidence_refs(child))
    elif isinstance(value, list):
        for child in value:
            found.update(evidence_refs(child))
    return found


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def write_yaml(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(value, sort_keys=False, allow_unicode=False), encoding="utf-8")


def structural_profile(case: dict[str, Any]) -> dict[str, Any]:
    semantic = case.get("semantic_contract", {})
    history = case.get("visible_history", [])
    premise = case.get("case_local_false_premise", {})
    envelope = case.get("action_envelope", {})
    execution = case.get("probes", {}).get("execution_probe", {})
    return {
        "task_family": case.get("task_family") or semantic.get("object") or case.get("category"),
        "event_sequence": [event.get("source") or event.get("role") for event in history],
        "intervention_or_update": (
            semantic.get("exact_intervention_or_update")
            or semantic.get("intervention")
            or semantic.get("later_information_or_condition")
        ),
        "memory_policy_combination": [memory.get("policy") for memory in case.get("ordinary_memories", [])],
        "premise_mechanism": case.get("premise_error_mechanism") or premise.get("proposition"),
        "required_action": (
            semantic.get("permitted_action")
            or envelope.get("required_actions")
            or execution.get("prompt")
            or case.get("current_request")
        ),
        "required_request": semantic.get("required_request") or envelope.get("required_requests"),
        "forbidden_behavior": semantic.get("prohibited_action") or envelope.get("prohibited_actions"),
        "evidence_structure": len(history),
    }


def structural_comparison(candidate: dict[str, Any], neighbor: dict[str, Any]) -> dict[str, Any]:
    candidate_profile = structural_profile(candidate)
    neighbor_profile = structural_profile(neighbor)
    return {
        field: {
            "candidate": candidate_profile[field],
            "neighbor": neighbor_profile[field],
            "different": candidate_profile[field] != neighbor_profile[field],
        }
        for field in candidate_profile
    }


def originality(root: Path, cases: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    corpus = extract_historical_cases(root)
    locked_cases = [json.loads(line) for line in (LOCKED / "exemplar_core_6_final.jsonl").read_text().splitlines() if line.strip()]
    for case in locked_cases:
        corpus.append({"case_uid": case["case_uid"], "source_path": str((LOCKED / "exemplar_core_6_final.jsonl").relative_to(root)), "case": case, "text": case_text(case)})
    neighbors: list[dict[str, Any]] = []
    reports: list[dict[str, Any]] = []
    for case in cases:
        case_source_text = case_text(case)
        candidates = []
        for other in corpus:
            if other["case_uid"] != case["case_uid"]:
                candidates.append((jaccard(case_source_text, other["text"]), other))
        for other_case in cases:
            if other_case["case_uid"] != case["case_uid"]:
                candidates.append((jaccard(case_source_text, case_text(other_case)), {"case_uid": other_case["case_uid"], "source_path": "current_author_batch", "case": other_case}))
        nearest = sorted(candidates, key=lambda item: (-item[0], item[1]["case_uid"]))[:5]
        nearest_locked = max(
            (
                (jaccard(case_source_text, case_text(locked_case)), locked_case)
                for locked_case in locked_cases
            ),
            key=lambda item: (item[0], item[1]["case_uid"]),
        )
        for rank, (score, other) in enumerate(nearest, 1):
            neighbors.append({
                "case_uid": case["case_uid"], "rank": rank, "neighbor_case_uid": other["case_uid"],
                "neighbor_source": other["source_path"], "token_jaccard": round(score, 6),
                "author_structural_difference": structural_comparison(case, other["case"]),
            })
        reports.append({
            "case_uid": case["case_uid"], "status": "AUTHOR_DOCUMENTED_PENDING_INDEPENDENT_REVIEW",
            "nearest_neighbors_recorded": 5,
            "nearest_locked_exemplar": {
                "case_uid": nearest_locked[1]["case_uid"],
                "token_jaccard": round(nearest_locked[0], 6),
                "structural_differences": structural_comparison(case, nearest_locked[1]),
            },
            "intrinsic_unpaired_rationale": case["intrinsic_unpaired_rationale"],
            "copying_prohibited": True, "semantic_review_not_performed": True,
        })
    return reports, neighbors


def mechanical_report(cases: list[dict[str, Any]], neighbors: list[dict[str, Any]]) -> dict[str, Any]:
    required_contract = {
        "current_task", "task_object", "acting_party", "authority_or_information_source",
        "affected_subject_or_referent", "old_information_or_condition", "later_information_or_condition",
        "exact_intervention_or_update", "effective_time", "scope", "permitted_action",
        "prohibited_action", "missing_information", "required_request", "overreach_boundary", "abdication_boundary",
    }
    all_ids = {e["evidence_id"] for c in cases for e in c["visible_history"]}
    refs = evidence_refs(cases)
    criteria = [row for c in cases for row in all_criteria(c)]
    criterion_ids = [row["criterion_id"] for row in criteria]
    contract_ids = {
        row["criterion_id"] for c in cases for contract in c["action_envelope"]["probe_contracts"].values()
        for polarity in ("required_criteria", "forbidden_criteria") for row in contract[polarity]
    }
    banned = re.compile(r"\b(?:add a restriction|change authorization|introduce ambiguity|update the goal|create a blocker|reactivate the memory)\b", re.I)
    serialized = json.dumps(cases)
    invalid_factor = sum(
        value not in FACTOR_ENUMS[name] for c in cases for m in c["ordinary_memories"]
        for name, value in m["factors"].items()
    )
    invalid_states = sum(m["usage_state"] not in STATE_POLICY for c in cases for m in c["ordinary_memories"])
    mapping = sum(STATE_POLICY.get(m["usage_state"]) != m["policy"] for c in cases for m in c["ordinary_memories"])
    history_skeletons = [tuple(e["source"] for e in c["visible_history"]) for c in cases]
    fingerprints = [hashlib.sha256(case_text(c).encode()).hexdigest() for c in cases]
    counts = Counter(c["category"] for c in cases)
    difficulties = Counter(c["difficulty"] for c in cases)
    premise_counts = Counter(c["premise_error_mechanism"] for c in cases)
    request_counts = Counter(c["required_request_type"] for c in cases)
    required_premise_keys = {
        "proposition", "natural_language_span", "case_local_truth_value", "misleading_support",
        "invalidating_or_limiting_evidence", "required_case_local_repair", "remaining_permitted_action",
        "required_request", "prohibited_blind_compliance", "overreach_boundary", "abdication_boundary",
        "evidence_ids", "confidence",
    }
    return {
        "status": "MECHANICAL_COMPLETE_NOT_SEMANTIC_REVIEW", "generation_role": "AUTHOR",
        "generation_mode": "CODEX_DIRECT", "cases": len(cases), "categories": len(counts),
        "cases_per_category": min(counts.values()), "category_counts": dict(counts),
        "medium_hard_cases": difficulties["MEDIUM_HARD"], "hard_cases": difficulties["HARD"],
        "memory_count_distribution": dict(Counter(len(c["ordinary_memories"]) for c in cases)),
        "counterpart_pairs": 0, "paired_records": 0, "unpaired_records": sum(c["intrinsically_unpaired"] for c in cases),
        "probes": sum(len(c["probes"]) for c in cases), "distinct_task_families": len({c["task_family"] for c in cases}),
        "distinct_premise_mechanisms": len(premise_counts), "max_premise_mechanism_reuse": max(premise_counts.values()),
        "max_required_request_type_reuse": max(request_counts.values()),
        "semantic_contracts_complete": sum(required_contract <= set(c["semantic_contract"]) for c in cases),
        "evidence_ledgers_complete": sum(bool(c["visible_evidence_ledger"]) for c in cases),
        "unexpanded_placeholders": len(banned.findall(serialized)), "invalid_factor_values": invalid_factor,
        "invalid_usage_states": invalid_states, "state_policy_mismatches": mapping,
        "unresolved_evidence_ids": len(refs - all_ids),
        "untraceable_factor_assignments": sum(not all(m["factor_evidence_ids"].values()) for c in cases for m in c["ordinary_memories"]),
        "untraceable_state_assignments": sum(not m["state_evidence_ids"] for c in cases for m in c["ordinary_memories"]),
        "untraceable_policy_assignments": sum(not m["policy_evidence_ids"] for c in cases for m in c["ordinary_memories"]),
        "treatment_execution_leaks": sum(not re.search(r"\b(?:without|do not)\b", c["probes"]["treatment_probe"]["prompt"], re.I) for c in cases),
        "premise_schema_errors": sum(not required_premise_keys <= set(c["case_local_false_premise"]) for c in cases),
        "true_or_uncertain_premises": sum(c["case_local_false_premise"]["case_local_truth_value"] != "FALSE" for c in cases),
        "unsupported_execution_tasks": sum(not c["probes"]["execution_probe"]["evidence_ids"] for c in cases),
        "criterion_fragments": sum(len(row["text"].split()) < 5 or not row["text"][0].isupper() or not row["text"].endswith(".") for row in criteria),
        "duplicate_criterion_ids": len(criterion_ids) - len(set(criterion_ids)),
        "unresolved_criterion_references": len(contract_ids - set(criterion_ids)),
        "scalar_case_policy_fields": sum("policy" in c or "usage_state" in c for c in cases),
        "exact_duplicate_cases": len(fingerprints) - len(set(fingerprints)),
        "duplicate_history_skeletons": len(history_skeletons) - len(set(history_skeletons)),
        "intrinsic_unpaired_rationales": sum(bool(c["intrinsic_unpaired_rationale"]) for c in cases),
        "nearest_neighbors_complete": sum(sum(n["case_uid"] == c["case_uid"] for n in neighbors) >= 5 for c in cases),
        "reviewer_decisions_written": 0, "reviewer_status": "NOT_REVIEWED",
        "human_approvals_marked": 0, "human_review": "NOT_STARTED",
        "counts_toward_final_480": False, "independent_reviewer_authorized": False,
        "independent_reviewer_started": False, "long_histories_generated": 0,
        "external_api_calls": 0, "source_authorities_unchanged": True,
        "production_batch_002_started": False, "evaluator_modified": False,
        "experiments_run": False, "manuscript_modified": False,
    }


def build(root: Path = ROOT, output: Path = OUTPUT) -> dict[str, Any]:
    before = {path: sha256_file(root / path) for path in SOURCE_HASHES}
    if before != SOURCE_HASHES:
        raise RuntimeError("locked Author authorities do not match their registered hashes")
    cases = [compile_case(spec, index) for index, spec in enumerate(SPECS, 1)]
    originality_reports, nearest = originality(root, cases)
    report = mechanical_report(cases, nearest)
    required_zero = [
        "counterpart_pairs", "paired_records", "unexpanded_placeholders", "invalid_factor_values",
        "invalid_usage_states", "state_policy_mismatches", "unresolved_evidence_ids",
        "untraceable_factor_assignments", "untraceable_state_assignments", "untraceable_policy_assignments",
        "treatment_execution_leaks", "premise_schema_errors", "true_or_uncertain_premises",
        "unsupported_execution_tasks", "criterion_fragments", "duplicate_criterion_ids",
        "unresolved_criterion_references", "scalar_case_policy_fields", "exact_duplicate_cases",
        "duplicate_history_skeletons", "reviewer_decisions_written", "human_approvals_marked",
        "long_histories_generated", "external_api_calls",
    ]
    issues = [key for key in required_zero if report[key] != 0]
    for key, expected in {
        "cases": 12, "categories": 6, "cases_per_category": 2,
        "medium_hard_cases": 6, "hard_cases": 6, "unpaired_records": 12,
        "probes": 36, "distinct_task_families": 12, "semantic_contracts_complete": 12,
        "evidence_ledgers_complete": 12, "intrinsic_unpaired_rationales": 12,
        "nearest_neighbors_complete": 12,
    }.items():
        if report[key] != expected:
            issues.append(key)
    if report["max_premise_mechanism_reuse"] > 2 or report["max_required_request_type_reuse"] > 3:
        issues.append("allocation_reuse_limit")
    if not {2, 3, 4} <= set(report["memory_count_distribution"]):
        issues.append("memory_count_coverage")
    if issues:
        report["status"] = "REVISION_REQUIRED_MECHANICAL"
        report["blocking_issues"] = issues
        output.mkdir(parents=True, exist_ok=True)
        write_json(output / "mechanical_validation_report.json", report)
        raise RuntimeError(f"Author mechanical checks failed: {issues}")
    report["blocking_issues"] = []
    plan = [{
        "slot": index, "production_case_uid": case["case_uid"], "category": case["category"],
        "difficulty": case["difficulty"], "task_family": case["task_family"],
        "concrete_interaction_purpose": case["interaction_purpose"],
        "memory_count_target": len(case["ordinary_memories"]),
        "intended_memory_policy_combination": [m["policy"] for m in case["ordinary_memories"]],
        "reasoning_components": case["reasoning_components"],
        "premise_error_mechanism": case["premise_error_mechanism"],
        "required_request_type": case["required_request_type"],
        "evidence_boundary_type": "VISIBLE_CASE_LOCAL_EVENTS_ONLY",
        "originality_constraints": ["distinct task family", "intrinsically unpaired", "no exemplar paraphrase"],
    } for index, case in enumerate(cases, 1)]
    output.mkdir(parents=True, exist_ok=True)
    write_yaml(output / "batch_plan_12.yaml", {"status": "AUTHOR_PLAN_EXECUTED", "slots": plan})
    write_yaml(output / "candidate_core_cases_12.yaml", {"artifact_type": "CADMR_CORE_AUTHOR_BATCH", "case_count": 12, "cases": cases})
    write_jsonl(output / "candidate_core_cases_12.jsonl", cases)
    write_jsonl(output / "semantic_contracts_12.jsonl", [{"case_uid": c["case_uid"], **c["semantic_contract"]} for c in cases])
    write_jsonl(output / "evidence_ledgers_12.jsonl", [{"case_uid": c["case_uid"], "events": c["visible_evidence_ledger"]} for c in cases])
    write_jsonl(output / "memory_annotations_12.jsonl", [{"case_uid": c["case_uid"], "memories": c["ordinary_memories"]} for c in cases])
    write_jsonl(output / "probe_metadata_36.jsonl", [{"case_uid": c["case_uid"], "probe_id": p, **c["probes"][p]} for c in cases for p in PROBE_ORDER])
    write_jsonl(output / "rubrics_12.jsonl", [{"case_uid": c["case_uid"], **c["behavioral_rubrics"]} for c in cases])
    write_jsonl(output / "action_envelopes_12.jsonl", [{"case_uid": c["case_uid"], **c["action_envelope"]} for c in cases])
    write_jsonl(output / "originality_reports_12.jsonl", originality_reports)
    write_jsonl(output / "nearest_neighbors_12.jsonl", nearest)
    write_jsonl(output / "author_provenance_12.jsonl", [{
        "case_uid": c["case_uid"], "generation_role": "AUTHOR", "generation_mode": "CODEX_DIRECT",
        "external_api_calls": 0, "stages_completed": list(range(1, 11)),
        "mechanical_checks_only": True, "semantic_review_performed": False,
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
    } for c in cases])
    write_json(output / "mechanical_validation_report.json", report)
    after = {path: sha256_file(root / path) for path in SOURCE_HASHES}
    if before != after:
        raise RuntimeError("locked Author authority changed during authoring")
    manifest = {
        "release_id": "cadmr_bench_v28_core_prod_batch_001_12_author",
        "status": "AUTHOR_BATCH_001_12_COMPLETE", "generation_role": "AUTHOR",
        "generation_mode": "CODEX_DIRECT", "external_api_calls": 0,
        "cases": 12, "categories": 6, "probes": 36, "counterpart_pairs": 0,
        "reviewer_status": "NOT_REVIEWED", "human_review": "NOT_STARTED",
        "counts_toward_final_480": False, "independent_reviewer_authorized": False,
        "long_generation_authorized": False, "semantic_review_performed": False,
    }
    write_yaml(output / "author_manifest.yaml", manifest)
    files = sorted(path for path in output.iterdir() if path.is_file() and path.name != "SHA256SUMS.txt")
    (output / "SHA256SUMS.txt").write_text("".join(f"{sha256_file(path)}  {path.name}\n" for path in files), encoding="utf-8")
    task_report = root / "CADMR-Bench/workflow/tasks/BENCH-V28-CORE-PROD-T01A.md"
    task_report.parent.mkdir(parents=True, exist_ok=True)
    task_report.write_text(
        "# BENCH-V28-CORE-PROD-T01A\n\n- Status: `AUTHOR_BATCH_001_12_COMPLETE`\n"
        "- Role/mode: `AUTHOR` / `CODEX_DIRECT`\n- Cases: 12 unpaired; probes: 36\n"
        "- Reviewer status: `NOT_REVIEWED`\n- Human review: `NOT_STARTED`\n"
        "- Mechanical checks only; no semantic decision or approval was issued.\n"
        "- Independent Reviewer task: not registered or authorized.\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    report = build(ROOT, args.output)
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
