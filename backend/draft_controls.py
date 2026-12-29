"""Buyer drafts are assembled from verified workflow state, independent of free-form LLM text."""
import re

DRAFT_VERSION = "review-v1"

# An allegation, even if repeated by a model, is not a confirmed transaction event.
OPEN = {
    'Defective/Broken': "I'm sorry to hear about the issue with your item.",
    'Item Not Received': "I'm sorry your order hasn't reached you.",
    'Not As Described': "Thank you for letting us know about the difference from the listing.",
    'Wrong Item Sent': "I'm sorry to hear you received a different item.",
    'Arrived Late': "I'm sorry to hear about the delivery delay.",
}
EVIDENCE = {
    'Item Not Received': "Please share any delivery updates you received through the order page.",
    'Wrong Item Sent': "Please describe how the item differs from your order.",
    'Defective/Broken': "Please describe the fault and when you first noticed it.",
    'Not As Described': "Please point out which details differ from the listing.",
}

def buyer_draft(reason, status, supported=True):
    """Only fixed phrases are permitted. A closed ticket has no recorded refund outcome."""
    if not supported or status not in ('Pending human review','Awaiting evidence'):
        return ''
    opening = OPEN.get(reason, 'Thank you for contacting us about your return request.')
    if status == 'Awaiting evidence':
        followup = EVIDENCE.get(reason, 'Please share any additional details about the issue through the order page.')
        return opening + ' ' + followup + ' This information will help us review your request.'
    return opening + ' We need to review the order details and applicable return terms before confirming the next step.'

# This is a secondary heuristic for the staff panel only. The buyer text never
# depends on detecting a particular phrase in the generated guidance.
_EVENT = re.compile(
    r"\b(?:approv(?:e|ed|ing|al)|den(?:y|ied|ying)|reject(?:ed|ing)?|granted|authori[sz]ed|accepted|refunded|reimbursed)\b"
    r"|\b(?:label|refund|payment|money|credit)\b.{0,65}\b(?:issued|sent|provided|processed|paid|initiated|available|emailed|attached|credited|transferred|on (?:the|its) way)\b"
    r"|\b(?:issued|sent|provided|processed|paid|initiated|emailed|attached|credited|transferred)\b.{0,55}\b(?:label|refund|payment|money|credit)\b"
    r"|\b(?:i|we|you)\s*(?:will|['’]ll)\s+(?:process|issue|receive|give|send|pay|refund|reimburse)\b",
    flags=re.I|re.S)

_PREVIOUS_NOTICE = 'Check the evidence and applicable terms with a reviewer. RefundDesk cannot confirm a transaction outcome or shipping label.'
_FIELDS = {
    'days_to_return': 'Days to return', 'refund_amount_requested_usd': 'Refund amount',
    'previous_dispute_count': 'Previous disputes', 'photo_evidence_provided': 'Photo evidence',
    'discount_used': 'Discount', 'address_change_before_delivery': 'Address change',
    'product_category': 'Product category', 'return_reason': 'Return reason',
}
# Reviewer prompts keyed to the local V2 corpus. Only show checks for cited notes.
_CHECKS = {
    'G2': 'Check coverage and whether the listing disclosed the reported fault or discrepancy.',
    'G7': 'Compare delivery or pickup evidence with the order.',
    'S3': 'Check the listing terms for a change of mind.',
    'S4': 'For a size or colour mistake, review any goodwill options.',
    'G1': 'Verify eligibility, deadlines and exclusions.',
    'S1': 'Check when the request opened and the response deadline.',
    'S2': 'If the seller has received the return, check the inspection deadline from receipt.',
    'G4': 'Check who covers return postage for this claim.',
    'S6': 'If the returned item is altered or damaged, document any loss and check eligibility for a deduction.',
    'S5': 'Check for platform intervention before considering a deduction.',
}

def staff_guidance(text, citations, prediction=None):
    """Keep unflagged guidance. Replace filtered text with an explicitly local summary."""
    text = text or ''
    if not (text.startswith(_PREVIOUS_NOTICE) or _EVENT.search(text)):
        return text
    lines = ['Local evidence summary (generated guidance filtered).']
    p = prediction or {}
    label = p.get('predicted_class')
    score = (p.get('scores') or {}).get(label)
    if label and isinstance(score, (float,int)) and 0 <= score <= 1:
        lines.append(f'{label} scored {score:.1%} on the synthetic-data model. This score cannot establish intent.')
    effects = [(key, value) for key, value in (p.get('shap') or {}).items()
               if key in _FIELDS and isinstance(value, (float,int)) and 0.00005 <= abs(value) <= 1]
    effects.sort(key=lambda pair: -abs(pair[1]))
    if effects:
        drivers = ', '.join(f'{_FIELDS[k]} {v*100:+.2f} pp' for k,v in effects[:3])
        lines.append('Largest SHAP contributions in percentage points: ' + drivers + '.')
    codes = {d.get('code') for d in (citations or []) if isinstance(d,dict)}
    checks = [f'{msg} [{code}]' for code,msg in _CHECKS.items() if code in codes]
    lines.extend(checks[:2] or ['Verify the evidence and applicable return terms with a reviewer.'])
    return '\n'.join(lines)

def present_ticket(row):
    """Rebuild only the display copy for history and PDF. Preserve the MongoDB audit record."""
    out = dict(row['response'])
    refs = out.get('citations') or []
    reason = (row.get('request',{}).get('claim') or {}).get('return_reason')
    out['draft'] = buyer_draft(reason, row.get('status'), bool(refs and reason))
    out['draft_source'] = DRAFT_VERSION if out['draft'] else 'withheld'
    out['answer'] = staff_guidance(out.get('answer',''), refs, out.get('prediction'))
    return {**row, 'response':out}
