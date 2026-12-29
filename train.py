# %% [markdown]
# # ReturnEase · SWE402
# ## Tasks 2a and 2b | From a return request to a model score
# A merchant wants to identify patterns worth reviewing in a new return request. One row is one order under review. The four labels describe simulated cases and do not prove buyer intent.
#
# Source · [Sarvesh Chhetri's dataset card](https://huggingface.co/datasets/sarveshchhetri/E-commerce_return_abuse_detection_dataset) (synthetic, Apache 2.0). The eBay policy documents are a separate source. Run in order from the extracted project root with the analysis dependencies. Running the final cells replaces the local model and evaluation artefacts.
# %%
from pathlib import Path
import os, json, hashlib, sys
if not Path('data/returns.csv').is_file() and Path('../data/returns.csv').is_file():
    os.chdir('..')
sys.path.insert(0, str(Path.cwd()))
from threadpoolctl import threadpool_limits
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.model_selection import StratifiedGroupKFold, ParameterGrid
from sklearn.preprocessing import StandardScaler, OneHotEncoder, LabelEncoder
from sklearn.impute import SimpleImputer
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.cluster import KMeans
from sklearn.metrics import (silhouette_score, classification_report, confusion_matrix,
                             f1_score, accuracy_score, balanced_accuracy_score)
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier
from backend.features import RAW, CAT, NUM, features
import joblib
seed = 402
out = Path('results')
out.mkdir(exist_ok=True)
file = Path('data/returns.csv')
assert hashlib.sha256(file.read_bytes()).hexdigest() == 'c5f9e0b9f75822b171fd4dc08e4b55cb9b5642999e8da3b35894b6133ba9095e', 'This analysis is pinned to the supplied dataset.'
df = pd.read_csv(file)
print('Shape:', df.shape)
print(df.head(5).T.to_string())
df.info()
# %% [markdown]
# ## 1 · Is the file suitable for training?
# Check exact duplicate rows before testing order keys. Repeated customers may have distinct transactions. A zero discount, zero disputes or no photo is valid.
# %%
print(df.describe().T.round(2).to_string())
print(df.describe(include='object').T.to_string())
blanks = 0
for c in df.select_dtypes('object'):
    df[c] = df[c].str.strip()
    blanks += int(df[c].eq('').sum())
    df[c] = df[c].replace('', np.nan)
stats = pd.DataFrame({'dtype':df.dtypes.astype(str),'missing':df.isna().sum(),'distinct':df.nunique()})
fields = pd.read_csv('analysis/fields.csv').set_index('field')
assert list(fields.index) == list(df.columns)
stats = stats.join(fields)
stats.to_csv(out/'field_audit.csv')
print(stats.to_string())
dup = int(df.duplicated().sum())
df = df.drop_duplicates().reset_index(drop=True)
print(pd.crosstab(df.abuse_type,df.abuse_label))
# %% [markdown]
# ## 2 · Check logical consistency and separate the target
# Inspect dates, amounts, binary fields and historical counts. Conflicting keys or broken logic should be investigated at source. Never fabricate a corrective value. The imputation steps below are fit only on training rows if any inputs are missing.
# %%
elapsed = (pd.to_datetime(df.return_date,errors='coerce')-pd.to_datetime(df.order_date,errors='coerce')).dt.days
flags = ['photo_evidence_provided','discount_used','address_change_before_delivery']
invalid = {
    'duplicate_order_ids':df.order_id.duplicated().sum(),
    'bad_dates':((elapsed != df.days_to_return) | (elapsed < 0)).sum(),
    'bad_totals':((df.total_returns_lifetime > df.total_orders_lifetime) | (df.total_orders_lifetime<=0)).sum(),
    'bad_rate':((100*df.total_returns_lifetime/df.total_orders_lifetime-df.return_rate_pct).abs()>0.050001).sum(),
    'bad_flags':((~df[flags].isin([0,1]))&df[flags].notna()).sum().sum(),
    'invalid_amounts':(df.refund_amount_requested_usd<=0).sum(),
    'negative_disputes':(df.previous_dispute_count<0).sum(),
    'missing_keys_or_target':df[['order_id','customer_id','abuse_type']].isna().sum().sum()
}
audit = dict(rows=len(df),columns=df.shape[1],missing=int(df.isna().sum().sum()),blanks=blanks,
             exact_duplicates=dup,customers=df.customer_id.nunique(),**{k:int(v) for k,v in invalid.items()})
print(audit)
assert not any(invalid.values())
groups = df.customer_id.copy()
le = LabelEncoder()
y = le.fit_transform(df.abuse_type)
labels = le.classes_.tolist()
raw = df.drop(columns=['order_id','customer_id','abuse_type','abuse_label'])
selected = fields.query("role == 'Use'").index.tolist()
assert set(selected)==set(RAW)
raw = raw[RAW]
X = features(raw)
print('Selected fields:',list(raw.columns))
print(X.head().to_string(index=False))
# %% [markdown]
# ## 3 · Keep customers separate
# Split five stratified groups into three training folds, one validation fold and one test fold. This is a fixed holdout, not a five-fold performance average. The split follows the earlier prototype for comparability. Its test results have already been seen in that project, so a new external evaluation would be stronger.
# %%
splitter = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
folds = [i for _,i in splitter.split(X,y,groups)]
test,valid = folds[:2]
train = np.concatenate(folds[2:])
parts = {'train':train,'validation':valid,'test':test}
for a,b in [('train','test'),('train','validation'),('validation','test')]:
    assert set(groups[parts[a]]).isdisjoint(groups[parts[b]])
counts = pd.DataFrame({k:df.abuse_type.iloc[idx].value_counts() for k,idx in parts.items()})
print(counts)
counts.to_csv(out/'split_counts.csv')
audit['split_sizes'] = {k:len(v) for k,v in parts.items()}
(out/'audit.json').write_text(json.dumps(audit,indent=2))
t = df.iloc[train].copy()
# %% [markdown]
# ## 4 · Which values deserve investigation?
# Compute 1.5 IQR fences on training claims. Counts can overlap across fields. Examine patterns by class before deciding whether unusual cases should be removed.
# %%
measures = ['refund_amount_requested_usd','days_to_return','previous_dispute_count']
outliers = []
for name in measures:
    q1,q3 = t[name].quantile([.25,.75])
    lo,hi = q1-1.5*(q3-q1), q3+1.5*(q3-q1)
    mask = ~t[name].between(lo,hi)
    dist = t.loc[mask,'abuse_type'].value_counts().reindex(labels,fill_value=0)
    outliers.append(dict(feature=name,low=lo,high=hi,count=mask.sum(),pct=100*mask.mean(),**dist.to_dict()))
fences = pd.DataFrame(outliers).set_index('feature')
print(fences.round(3).to_string())
fences.to_csv(out/'iqr.csv')
print('Refund skew before and after log1p:',t[measures[0]].skew(),X.loc[train,'log_refund_usd'].skew())
# %% [markdown]
# Unusual amounts and long intervals carry information about these simulated labels. Retain logically possible observations. The log transformation compresses the dollar scale for logistic regression. It does not correct synthetic data bias.
# %%
plt.rcParams.update({'figure.dpi':105,'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
palette = ['#D55649','#208776','#CA861A','#6554C0']
def save(fig, name):
    fig.tight_layout()
    fig.savefig(out/(name+'.png'),dpi=155,bbox_inches='tight')
    plt.show()
    plt.close(fig)
fig,ax = plt.subplots(1,2,figsize=(11,3.6))
t.abuse_type.value_counts().reindex(labels).plot.barh(ax=ax[0],color=palette)
ax[0].set(xlabel='Training claims',ylabel='',title='Class imbalance')
box = ax[1].boxplot([t.loc[t.abuse_type==v,'days_to_return'] for v in labels],
                    tick_labels=labels,orientation='horizontal',patch_artist=True)
for patch,color in zip(box['boxes'],palette):
    patch.set_facecolor(color)
ax[1].set(xlabel='Days from order',title='Order-to-return interval')
save(fig,'training')
# %% [markdown]
# ## 5 · Which differences matter for review?
# Compare within-category percentages instead of raw counts. Spearman correlation checks monotone associations between inputs. A low pairwise correlation cannot establish independence.
# %%
medians = t.groupby('abuse_type')[measures].median()
print(medians)
medians.to_csv(out/'medians.csv')
cat = pd.crosstab(t.product_category,t.abuse_type,normalize='index').reindex(columns=labels)
print((cat*100).round(1))
cat.to_csv(out/'mix.csv')
corr = t[measures+flags].corr(method='spearman')
corr.to_csv(out/'spearman.csv')
fig,ax = plt.subplots(1,2,figsize=(12,5))
cat.sort_values('Wardrobing').plot.barh(stacked=True,color=palette,ax=ax[0],width=.76)
ax[0].legend(fontsize=8,ncol=2,loc='lower center',bbox_to_anchor=(.5,1.01))
ax[0].set(xlabel='Fraction of claims within category',ylabel='')
short=['Refund','Days','Disputes','Photo','Discount','Address']
ax[1].imshow(corr,cmap='RdBu_r',vmin=-1,vmax=1)
ax[1].set_xticks(range(6),short,rotation=35,ha='right')
ax[1].set_yticks(range(6),short)
ax[1].set_title('Spearman correlation')
for i,j in np.ndindex(corr.shape):
    ax[1].text(j,i,f'{corr.iloc[i,j]:.2f}',ha='center',va='center',color='white' if i==j else 'black')
save(fig,'patterns')
# %% [markdown]
# ## 6 · Can we describe groups without using the label?
# Cluster claims on three scaled continuous or count variables. Use inertia and a fixed 2,000-row silhouette sample to compare k from 2 to 7. Labels only describe clusters after fitting. Profile a claim, not a person.
# %%
z = X.iloc[train][['log_refund_usd','days_to_return','previous_dispute_count']]
z = make_pipeline(SimpleImputer(strategy='median'),StandardScaler()).fit_transform(z)
scores,models = [],{}
with threadpool_limits(limits=1):
    for k in range(2,8):
        km = KMeans(n_clusters=k,n_init=10,random_state=seed).fit(z)
        models[k] = km
        sil = silhouette_score(z,km.labels_,sample_size=2000,random_state=seed)
        scores.append(dict(k=k,inertia=km.inertia_,silhouette=sil))
curve = pd.DataFrame(scores)
chosen = int(curve.loc[curve.silhouette.idxmax(),'k'])
print(curve.round(4))
curve.to_csv(out/'k_selection.csv',index=False)
t['segment'] = models[chosen].labels_+1
profiles = t.groupby('segment')[measures].median()
profiles.insert(0,'size',t.groupby('segment').size())
profiles = profiles.join(pd.crosstab(t.segment,t.abuse_type,normalize='index')*100)
print(profiles.round(2).to_string())
profiles.to_csv(out/'segments.csv')
fig,ax=plt.subplots(1,3,figsize=(12,3.5))
for a,v in zip(ax[:2],['inertia','silhouette']):
    a.plot(curve.k,curve[v],'-o',color='#5749bd')
    a.axvline(chosen,color='#ce5c48',ls='--')
    a.set(xlabel='Clusters',title=v.title())
profiles[labels].plot.barh(stacked=True,color=palette,legend=False,ax=ax[2])
ax[2].set(xlabel='Class mix (%)',title='Labels after clustering')
fig.legend(labels=labels,handles=ax[2].containers,loc='lower center',ncol=4,bbox_to_anchor=(.5,-.1))
save(fig,'clustering')
# %% [markdown]
# ## 7 · Preprocessing and experiments
# Compare a majority baseline, logistic regression, random forests and boosted trees. Scale numeric inputs after median imputation and use a most-frequent fallback before one-hot encoding. The split is fixed across candidates. Test two weighting schemes to examine minority recall without changing validation prevalence.
# %%
def transformer():
    numeric = make_pipeline(SimpleImputer(strategy='median'), StandardScaler())
    nominal = make_pipeline(SimpleImputer(strategy='most_frequent'), OneHotEncoder(handle_unknown='ignore',sparse_output=False))
    return ColumnTransformer([('num',numeric,NUM),('cat',nominal,CAT)])
def candidate(family,params):
    if family=='Majority':
        return DummyClassifier(strategy='most_frequent')
    if family=='LR':
        return LogisticRegression(random_state=seed,max_iter=650,**params)
    if family=='RF':
        return RandomForestClassifier(random_state=seed,n_jobs=3,n_estimators=100,**params)
    return XGBClassifier(random_state=seed,n_jobs=3,tree_method='hist',eval_metric='mlogloss',**params)
grids = {'Majority':{},'LR':dict(C=[.1,1]),
         'RF':dict(max_depth=[8,14],min_samples_leaf=[2,8]),
         'XGB':dict(max_depth=[3,6],n_estimators=[80,150],learning_rate=[.1])}
def fit(family,params,weighted,indices):
    estimator = candidate(family,params)
    pipe = make_pipeline(transformer(),estimator)
    weights = compute_sample_weight('balanced',y[indices]) if weighted else None
    kw = {pipe.steps[-1][0]+'__sample_weight':weights} if weighted else {}
    with threadpool_limits(limits=1,user_api='blas'):
        pipe.fit(X.iloc[indices],y[indices],**kw)
    return pipe
rows = []
for family,grid in grids.items():
    for params in ParameterGrid(grid):
        for weighted in ([False] if family=='Majority' else [False,True]):
            pipe = fit(family,params,weighted,train)
            guess = pipe.predict(X.iloc[valid])
            rows.append(dict(model=family,parameters=json.dumps(params),balanced=weighted,
                    accuracy=accuracy_score(y[valid],guess),macro_f1=f1_score(y[valid],guess,average='macro'),
                    balanced_accuracy=balanced_accuracy_score(y[valid],guess)))
board = pd.DataFrame(rows).sort_values('macro_f1',ascending=False)
print(board.round(5).to_string(index=False))
board.to_csv(out/'validation.csv',index=False)
winner = board.iloc[0]
print('Highest validation macro F1:',winner.to_dict())
# %% [markdown]
# ## 8 · Refit once and inspect the held-out errors
# Give equal weight to the four class F1 scores. After selection, refit on training plus validation data. Check recall separately because the majority class can hide missed cases.
# %%
dev = np.r_[train,valid]
model = fit(winner.model,json.loads(winner.parameters),winner.balanced,dev)
pred = model.predict(X.iloc[test])
metrics = classification_report(y[test],pred,target_names=labels,output_dict=True)
cm = confusion_matrix(y[test],pred)
print(classification_report(y[test],pred,target_names=labels,digits=4))
print(pd.DataFrame(cm,index=labels,columns=labels))
pd.DataFrame(cm,index=labels,columns=labels).to_csv(out/'confusion.csv')
(out/'test.json').write_text(json.dumps(dict(winner=winner.to_dict(),metrics=metrics),indent=2))
fig,ax = plt.subplots(1,2,figsize=(11,4.1))
best = board.drop_duplicates('model').sort_values('macro_f1')
ax[0].barh(best.model,best.macro_f1,color='#5345bf')
ax[0].set(xlim=(0,1.03),title='Validation macro F1')
ax[1].imshow(cm/cm.sum(1,keepdims=True),vmin=0,vmax=1,cmap='Purples')
ax[1].set_xticks(range(4),labels,rotation=27,ha='right')
ax[1].set_yticks(range(4),labels)
ax[1].set(title='Test counts, shaded by row share',xlabel='Predicted',ylabel='Actual')
for i,j in np.ndindex(cm.shape):
    ax[1].text(j,i,str(cm[i,j]),ha='center',va='center',color='white' if cm[i,j]/cm[i].sum()>.55 else 'black')
save(fig,'evaluation')
# %% [markdown]
# ## 9 · Export, reload and score a new combination
# Save the fitted transformations together with the classifier. The app needs neither the CSV nor a lookup identifier. The reference rows below are anonymous feature vectors used to compute SHAP, never sample cases for display.
# %%
schema = {k:sorted(raw.iloc[dev][k].dropna().unique().tolist()) for k in CAT}
assert all(set(raw.iloc[test][k]).issubset(v) for k,v in schema.items())
metadata = dict(categories=schema,labels=labels,model=winner.model+'-v2',
                ranges={k:[float(raw.iloc[dev][k].min()),float(raw.iloc[dev][k].max())] for k in measures})
joblib.dump(model,'backend/model.joblib',compress=3)
Path('backend/meta.json').write_text(json.dumps(metadata,indent=2))
raw.iloc[train].sample(32,random_state=seed).to_json('backend/reference.json',orient='records',indent=2)
new = dict(product_category='Electronics',return_reason='Defective/Broken',refund_amount_requested_usd=348.27,
           days_to_return=4,previous_dispute_count=3,photo_evidence_provided=1,discount_used=0,address_change_before_delivery=0)
assert not raw.eq(pd.Series(new),axis=1).all(axis=1).any()
loaded = joblib.load('backend/model.joblib')
assert np.array_equal(pred,loaded.predict(X.iloc[test]))
print('Unseen combination:', new)
print(dict(zip(labels,loaded.predict_proba(features([new]))[0].round(5).tolist())))
(out/'new_claim.json').write_text(json.dumps(new,indent=2))
# %% [markdown]
# ## 10 · Explain a prediction without changing the model
# Exact interventional SHAP evaluates 256 subsets of eight original fields, averaging over 32 fixed training reference rows. The reference set is small, so effects depend on the chosen background. Some hybrid inputs may be implausible when features depend on each other. Scores are uncalibrated and contributions are not causal.
# %%
from backend import scoring
import importlib
importlib.reload(scoring)
explanation = scoring.assess(new)
print(explanation['predicted_class'],explanation['scores'])
print('Baseline:',explanation['base'])
pp = pd.Series(explanation['shap'])*100
print(pp.round(3).to_string())
assert abs(explanation['base']+sum(explanation['shap'].values())-max(explanation['scores'].values()))<1e-6
assert np.allclose(list(explanation['scores'].values()),loaded.predict_proba(features([new]))[0])
fig,ax=plt.subplots(figsize=(8,3.5))
pp[::-1].plot.barh(ax=ax,color=['#5546be' if v>=0 else '#208776' for v in pp[::-1]])
ax.axvline(0,color='#23324a',lw=.9)
ax.set(xlabel='Change in percentage points',title='SHAP contributions to '+explanation['predicted_class'])
save(fig,'shap')
(out/'example.json').write_text(json.dumps({'request':new,'response':explanation},indent=2))
