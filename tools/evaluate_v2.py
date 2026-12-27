"""Experimental, group-disjoint holdout. Only verified binary labels."""
import json,sys
import numpy as np
from sklearn import metrics as M
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from evaluate_profiles import interval_wilson

def evaluate(rows):
    if any(x.get('split') not in ('train', 'test') for x in rows):
        raise ValueError('Each row needs split=train or split=test')
    train,test=([x for x in rows if x.get('split')==s] for s in ('train','test'))
    for data in train,test:
        if {x.get('origin') for x in data}!={'human','machine'}:
            raise ValueError('Both verified labels required per split')
        for x in data:
            if x.get('approved') is not True or not all(x.get(k) for k in ('id','author','family','evidence')):
                raise ValueError('Missing provenance or split group')
        if len({x['id'] for x in data}) != len(data):
            raise ValueError('Duplicate document id within split')
    for key in ('author','family','id'):
        if {x[key] for x in train}&{x[key] for x in test}:raise ValueError('Leakage: '+key)
    # Fixed feature set avoids choosing columns from the test set.
    keys='cv delta wordH charH ttr service word3 start end wordLength'.split()
    def xy(data,cols):
        X=np.array([[x['features'][k] for k in cols] for x in data],dtype=float)
        if not np.isfinite(X).all():raise ValueError('Incomplete measurements')
        return X,np.array([int(x['origin']=='machine') for x in data])
    output={}
    for name,model in [('logistic',make_pipeline(StandardScaler(),LogisticRegression(max_iter=2000))),
                       ('forest',RandomForestClassifier(n_estimators=100,random_state=42))]:
        for omit in [None,*keys]:
            if name=='forest' and omit:continue
            cols=[k for k in keys if k!=omit]
            model.fit(*xy(train,cols))
            X,y=xy(test,cols)
            p=model.predict_proba(X)[:,1]
            pred=p>=.5
            tn,fp,fn,tp=map(int,M.confusion_matrix(y,pred).ravel())
            output[name+('/without_'+omit if omit else '')]=dict(
                matrix=[[tn,fp],[fn,tp]],accuracy=M.accuracy_score(y,pred),balanced=M.balanced_accuracy_score(y,pred),
                precision=M.precision_score(y,pred,zero_division=0),recall=M.recall_score(y,pred),
                f1=M.f1_score(y,pred),specificity=tn/(tn+fp),fpr=fp/(tn+fp),fnr=fn/(fn+tp),
                fpr_ci=interval_wilson(fp,tn+fp),roc_auc=M.roc_auc_score(y,p),
                average_precision=M.average_precision_score(y,p),brier=M.brier_score_loss(y,p),
                importance=dict(zip(cols,map(float,model.feature_importances_ if name=='forest' else model[-1].coef_[0]))))
    return output
if __name__=='__main__':
    with open(sys.argv[1],encoding='utf8') as f:print(json.dumps(evaluate([json.loads(s) for s in f]),indent=2))
