import numpy as np
import pandas as pd

RAW=['refund_amount_requested_usd','days_to_return','previous_dispute_count',
     'photo_evidence_provided','discount_used','address_change_before_delivery',
     'product_category','return_reason']
CAT=RAW[-2:]
NUM=RAW[1:-2]+['log_refund_usd']
def features(data):
    x=pd.DataFrame(data)[RAW].copy()
    x['log_refund_usd']=np.log1p(x.pop(RAW[0]))
    return x[NUM+CAT]
