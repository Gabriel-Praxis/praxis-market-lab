"""Typed quarterly-release guidance comparisons. No sentiment model or order API."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

MATCH_KEYS=('ticker','target_fiscal_year','metric','basis','currency','unit')


def aware(value):
    result=datetime.fromisoformat(value.replace('Z','+00:00'))
    if result.tzinfo is None or result.utcoffset() is None:
        raise ValueError('Timezone required')
    return result


def validate(record):
    for key in ('record_id','source_url','source_sha256','release_date',*MATCH_KEYS):
        if not record.get(key):raise ValueError('Missing '+key)
    digest=record['source_sha256']
    if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
        raise ValueError('Source SHA-256 required')
    day=date.fromisoformat(record['release_date'])
    first,processed=aware(record['first_seen_at']),aware(record['processed_at'])
    if processed<first or first.date()<day:raise ValueError('Inconsistent evidence times')
    if type(record['sequence']) is not int or record['sequence'] not in range(4):
        raise ValueError('Quarter sequence must be 0 through 3')
    if record['guidance_status'] not in ('numeric','not_stated'):
        raise ValueError('Invalid guidance status')
    if type(record['scope_change']) is not bool:raise ValueError('Explicit scope-change flag required')
    if (record['metric'],record['basis'],record['currency'],record['unit']) != (
            'annual_total_revenue','reported_total_revenue','USD','billion'):
        raise ValueError('This pilot supports only reported annual total revenue in USD billions')
    if record['guidance_status']=='not_stated':
        if record['revenue_low'] is not None or record['revenue_high'] is not None:
            raise ValueError('Missing guidance cannot have numeric values')
    else:
        try:low,high=Decimal(str(record['revenue_low'])),Decimal(str(record['revenue_high']))
        except InvalidOperation:raise ValueError('Invalid numeric range') from None
        if not low.is_finite() or not high.is_finite() or not 0<low<=high:
            raise ValueError('Invalid numeric range')
    if len(record.get('evidence_excerpt','').split())>25:
        raise ValueError('Evidence extract exceeds short-quote limit')


def available_records(records, as_of):
    """Actual observed visibility, never backdated to a release calendar date."""
    cutoff=aware(as_of)
    result=[]
    for record in records:
        validate(record)
        if max(aware(record['first_seen_at']),aware(record['processed_at']))<=cutoff:
            result.append(record)
    return result


def compare(current, prior):
    validate(current)
    result=dict(record_id=current['record_id'],ticker=current['ticker'],
        target_fiscal_year=current['target_fiscal_year'],sequence=current['sequence'],
        release_date=current['release_date'],prior_record_id=prior['record_id'] if prior else None,
        eligible=False,exclusion_reason=None,direction=None,midpoint_change_fraction=None)
    if current['sequence']==0:
        result['exclusion_reason']='initial_annual_guidance_baseline';return result
    if current['guidance_status']!='numeric':
        result['exclusion_reason']='annual_revenue_not_stated_in_this_release';return result
    if prior is None:
        result['exclusion_reason']='no_prior_collected_reference';return result
    validate(prior)
    if any(current[k]!=prior[k] for k in MATCH_KEYS):
        result['exclusion_reason']='incompatible_issuer_period_or_metric';return result
    if date.fromisoformat(prior['release_date'])>=date.fromisoformat(current['release_date']):
        raise ValueError('Prior release must strictly precede current release')
    if prior['sequence']+1!=current['sequence'] or prior['guidance_status']!='numeric':
        result['exclusion_reason']='prior_quarter_reference_unresolved';return result
    if current['scope_change'] or prior['scope_change']:
        result['exclusion_reason']='material_consolidation_scope_change';return result
    old=(Decimal(str(prior['revenue_low']))+Decimal(str(prior['revenue_high'])))/2
    new=(Decimal(str(current['revenue_low']))+Decimal(str(current['revenue_high'])))/2
    delta=new-old
    result.update(eligible=True,prior_midpoint=float(old),current_midpoint=float(new),
                  midpoint_change_fraction=float(delta/old),
                  direction='midpoint_up' if delta>0 else 'midpoint_down' if delta<0 else 'unchanged')
    return result


def build_features(records):
    identities=set();slots=set()
    for record in records:
        validate(record)
        slot=(record['ticker'],record['target_fiscal_year'],record['sequence'])
        if record['record_id'] in identities or slot in slots:
            raise ValueError('Duplicate evidence/quarter slot; revisions need an explicit version workflow')
        identities.add(record['record_id']);slots.add(slot)
    previous={};result=[]
    for record in sorted(records,key=lambda r:(r['release_date'],r['ticker'])):
        key=(record['ticker'],record['target_fiscal_year'])
        result.append(compare(record,previous.get(key)))
        # Missing guidance remains the immediate prior release. Never carry through silence.
        previous[key]=record
    return result
