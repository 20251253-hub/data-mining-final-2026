"""Visualize independent assay filters and leave-one-source-group-out coverage.

Frozen, already analyzed records only. Run from any directory; no network calls.
The output is a candidate figure, not a change to the accepted Solar report.
"""
from pathlib import Path
import hashlib
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent/'output'
TABLES=ROOT/'experiment/results/tables'
DRUGS=['diazepam','lorazepam','fluvoxamine']
PROFILES=['strict_primary','include_AC50_sensitivity','allow_flagged_ranges_diagnostic']
PAIRS=[('diazepam','fluvoxamine'),('lorazepam','fluvoxamine'),('diazepam','lorazepam')]
COLORS=['#31688e','#35a184','#9363aa']


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare():
    profiles=pd.read_csv(TABLES/'quantitative_filter_sensitivity.csv')
    coverage=pd.read_csv(TABLES/'activity_filter_audit.csv')
    exclusions=pd.read_csv(TABLES/'leave_one_source_group_out.csv')
    matched=pd.read_csv(TABLES/'sensitivity_matched_contexts.csv')
    assert len(profiles)==9 and not profiles.duplicated(['profile','drug']).any()
    counts=profiles.pivot(index='profile',columns='drug',values='records').loc[PROFILES,DRUGS]
    # This is a profile statistic repeated across three drug rows, not three counts.
    assert profiles.groupby('profile').multi_drug_contexts_in_profile.nunique().eq(1).all()
    context=profiles.groupby('profile').multi_drug_contexts_in_profile.first().loc[PROFILES]
    assert counts.loc['strict_primary'].tolist()==coverage.set_index('drug').loc[DRUGS,'quantitative_eligible'].tolist()
    groupcols=['assay_chembl_id','target_chembl_id','standard_type','standard_units','study_key']
    for profile in PROFILES:
        part=matched.loc[matched.profile.eq(profile)]
        assert len(part[groupcols].drop_duplicates())==context[profile]
        if len(part):assert part.groupby(groupcols).drug.nunique().ge(2).all()
    summaries=[]
    for a,b in PAIRS:
        part=exclusions.loc[exclusions.drug_a.eq(a)&exclusions.drug_b.eq(b)].copy()
        assert part.excluded_source_group.is_unique
        assert part.baseline_shared_targets.nunique()==1
        assert part.remaining_shared_targets.notna().all(), 'Missing coverage needs a separate visual encoding.'
        assert part.remaining_shared_targets.ge(0).all()
        assert part.remaining_shared_targets.le(part.baseline_shared_targets).all()
        smallest=part.remaining_shared_targets.min()
        selected=part.loc[part.remaining_shared_targets.eq(smallest)]
        summaries.append({'drug_a':a,'drug_b':b,'source_groups_tested':len(part),
                          'baseline_shared_targets':int(part.baseline_shared_targets.iloc[0]),
                          'minimum_remaining_targets':int(smallest),
                          'maximum_remaining_targets':int(part.remaining_shared_targets.max()),
                          'largest_drop_source_groups':';'.join(selected.excluded_source_group),
                          'source_groups_at_minimum':len(selected)})
    return profiles,coverage,exclusions,matched,counts,context,pd.DataFrame(summaries)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    profiles,coverage,exclusions,matched,counts,context,summary=prepare()
    profiles.to_csv(OUT/'filter_profile_points.csv',index=False,lineterminator='\n')
    exclusions.to_csv(OUT/'source_exclusion_points.csv',index=False,lineterminator='\n')
    summary.to_csv(OUT/'source_exclusion_summary.csv',index=False,lineterminator='\n')
    base_n=int(coverage.all_human_target_BF_records.sum())
    first,second,third=[r for r in summary.itertuples()]
    assert first.largest_drop_source_groups==second.largest_drop_source_groups
    assert summary.source_groups_at_minimum.eq(1).all(), 'Tied minima need complete source labels.'
    bridge=matched.loc[matched.profile.eq('include_AC50_sensitivity'),['assay_chembl_id','study_key']].drop_duplicates()
    assert len(bridge)==1 and bridge.iloc[0].study_key==first.largest_drop_source_groups
    source_a=first.largest_drop_source_groups.replace(':',' ')
    source_b=third.largest_drop_source_groups.removeprefix('DOCUMENT:')
    minima_note=(f'Minima: {first.baseline_shared_targets}→{first.minimum_remaining_targets} and '
                 f'{second.baseline_shared_targets}→{second.minimum_remaining_targets} without {source_a}; '
                 f'{third.baseline_shared_targets}→{third.minimum_remaining_targets} without {source_b}.')
    with plt.rc_context({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,
                         'axes.spines.right':False,'pdf.fonttype':42,'savefig.facecolor':'white',
                         'figure.facecolor':'white','axes.labelcolor':'#243746','text.color':'#243746'}):
        fig=plt.figure(figsize=(7.0,6.1))
        grid=fig.add_gridspec(2,1,left=.255,right=.955,top=.84,bottom=.24,hspace=1.15,height_ratios=[1,1.05])
        ax=fig.add_subplot(grid[0]);bx=fig.add_subplot(grid[1])
        fig.text(.035,.980,'Data selection and source dependence',fontsize=13,weight='bold',va='top')
        fig.text(.035,.924,f'{base_n} ChEMBL human-target B/F records; eligibility is not activity or toxicity.',fontsize=9)
        fig.text(.035,.876,'A  Alternative filters: which records permit contextual comparison?',fontsize=9.5,weight='bold')
        positions=np.arange(3)
        left=np.zeros(3)
        for drug,color,hatch in zip(DRUGS,COLORS,['','///','...']):
            values=counts[drug].to_numpy()
            ax.barh(positions,values,left=left,height=.48,color=color,label=drug,hatch=hatch,edgecolor='white',linewidth=.35)
            for i,(start,v) in enumerate(zip(left,values)):
                if v>=6:ax.text(start+v/2,i,str(v),ha='center',va='center',color='white',fontsize=9,weight='bold',
                               bbox={'facecolor':color,'edgecolor':'none','pad':.25})
            left+=values
        for i,profile in enumerate(PROFILES):
            total=int(counts.loc[profile].sum())
            ax.text(total+1.0,i,str(total),va='center',fontsize=9,weight='bold')
            ax.text(80,i,str(int(context[profile])),va='center',ha='center',weight='bold',fontsize=11,
                    bbox={'boxstyle':'round,pad=.25','facecolor':'#f0f3f5','edgecolor':'#b0bec5'})
            if counts.loc[profile,'lorazepam']==1:
                loc=counts.loc[profile,'diazepam']+.5
                ax.annotate('1',(loc,i-.24),xytext=(loc,i-.50),ha='center',fontsize=8,
                            arrowprops={'arrowstyle':'-','color':'#55766d','lw':.6})
        ax.set(yticks=positions,yticklabels=[f'Strict primary\n(lorazepam = {counts.loc["strict_primary","lorazepam"]})','Strict + AC50','Quality flags allowed*'],xlim=(0,86),ylim=(2.52,-.72))
        ax.set_xticks([0,20,40,60]);ax.set_xlabel('Eligible records (stacked by drug)',fontsize=9)
        ax.text(80,-.65,'Matched\ncontexts',ha='center',va='bottom',fontsize=8)
        ax.spines['left'].set_visible(False);ax.tick_params(axis='y',length=0,pad=7)
        handles,labels=ax.get_legend_handles_labels()
        fig.legend(handles,labels,ncol=3,loc='center',bbox_to_anchor=(.59,.565),frameon=False,fontsize=8,
                   handlelength=1,columnspacing=1.2)
        fig.text(.035,.508,'Profiles are alternatives, not sequential losses. *Diagnostic only; outside-range values retained.',fontsize=8)
        fig.text(.035,.479,'A matched context contains separate single-drug records, not a combination experiment.',fontsize=8)
        fig.text(.035,.450,'B  How much does shared screening coverage depend on one source?',fontsize=9.5,weight='bold')
        for i,row in summary.iterrows():
            part=exclusions.loc[exclusions.drug_a.eq(row.drug_a)&exclusions.drug_b.eq(row.drug_b)]
            for value,group in part.groupby('remaining_shared_targets',sort=True):
                # Deterministic offsets prevent exact coincident marks from disappearing.
                offsets=np.linspace(-.115,.115,len(group)) if len(group)>1 else np.array([0.])
                bx.scatter(np.repeat(value,len(group)),i+offsets,s=8,color='#a8b5bf',alpha=.7,zorder=2,linewidths=0)
            bx.plot([row.minimum_remaining_targets,row.baseline_shared_targets],[i,i],color='#bac6ce',lw=1,zorder=1)
            bx.scatter(row.baseline_shared_targets,i,s=48,facecolor='white',edgecolor='#243746',linewidth=1.5,zorder=4)
            bx.scatter(row.minimum_remaining_targets,i,s=40,marker='D',color='#b65d17',zorder=5)
            bx.text(row.minimum_remaining_targets,i-.24,str(row.minimum_remaining_targets),ha='center',fontsize=9,color='#9c4b10',weight='bold')
            bx.text(row.baseline_shared_targets+2.2,i,str(row.baseline_shared_targets),va='center',fontsize=9,weight='bold')
        pair_labels=['Diazepam / fluvoxamine','Lorazepam / fluvoxamine','Diazepam / lorazepam*']
        tick_labels=[f'{label}\n{n} source-group removals' for label,n in zip(pair_labels,summary.source_groups_tested)]
        bx.set(yticks=range(3),yticklabels=tick_labels,xlim=(0,129),ylim=(2.6,-.6))
        bx.set_xticks([0,30,60,90,120]);bx.set_xlabel('Shared screened target IDs (includes inactive records)',fontsize=9)
        bx.spines['left'].set_visible(False);bx.tick_params(axis='y',length=0,pad=7,labelsize=8)
        handles=[Line2D([],[],marker='o',ls='',markerfacecolor='white',markeredgecolor='#243746',label='All sources'),
                 Line2D([],[],marker='.',ls='',color='#a8b5bf',label='One source group removed'),
                 Line2D([],[],marker='D',ls='',color='#b65d17',label='Largest drop (selected)')]
        fig.legend(handles=handles,ncol=3,frameon=False,loc='center',bbox_to_anchor=(.54,.133),fontsize=7.7,
                   handlelength=1,columnspacing=.9)
        fig.text(.035,.073,minima_note,fontsize=8)
        fig.text(.035,.046,'*Coverage reference pair. Sources include papers and datasets; ranges are not confidence intervals.',fontsize=8)
        fig.text(.035,.020,f'{source_a} also supplies the sole AC50 matched context ({bridge.iloc[0].assay_chembl_id}).',fontsize=8)
        stem=OUT/'07_data_selection_sensitivity'
        fig.savefig(stem.with_suffix('.png'),dpi=240)
        fig.savefig(stem.with_suffix('.pdf'),metadata={'CreationDate':None,'ModDate':None})
        plt.close(fig)
    paths=[TABLES/name for name in ['quantitative_filter_sensitivity.csv','activity_filter_audit.csv',
                                  'leave_one_source_group_out.csv','sensitivity_matched_contexts.csv']]
    manifest={'status':'candidate_for_Solar_report_revision','figure':'07_data_selection_sensitivity',
              'input_sha256':{p.relative_to(ROOT).as_posix():sha(p) for p in paths},
              'code_sha256':sha(Path(__file__)),'output_sha256':{p.name:sha(p) for p in
                  [stem.with_suffix('.png'),stem.with_suffix('.pdf'),OUT/'filter_profile_points.csv',OUT/'source_exclusion_points.csv',OUT/'source_exclusion_summary.csv']},
              'units':{'A':'Activity-record count; separate profile-level matched-context count','B':'Unique shared screened target IDs'},
              'transformations':['Sum per-drug record counts within each alternative profile.',
                 'Use one profile-level context count, never sum the repeated drug rows.',
                 'Show every one-source-group exclusion; select and label the minimum for each pair.',
                 'Vertical point offsets separate identical values; no statistical or confidence interpretation.'],
              'source_bridge':matched.loc[matched.profile.eq('include_AC50_sensitivity'),['assay_chembl_id','study_key']].drop_duplicates().to_dict('records'),
              'rendering':{'width_inches':7.0,'height_inches':6.1,'png_dpi':240,'minimum_font_pt':7.7,
                           'report_layout_note':'Print near 178 mm width. Increase the old 3.5-inch figure height cap for this panel figure; do not shrink it to that cap.'},
              'limits':['Source dependence is not effect size, activity, toxicity, or evidence of causation.',
                        'The three filter profiles are not consecutive screening stages.',
                        'Matched contexts use separately tested drugs, not mixture experiments.',
                        'Minima are explicitly selected across tested source-group exclusions, not confidence bounds.'],
              'checks':{'three_alternative_profiles':True,'context_counts_deduplicated':True,'context_counts_checked_against_records':True,
                        'all_exclusion_points_included':len(exclusions),'no_missing_exclusion_counts':True,'strict_counts_match_prior_audit':True},
              'purpose':'Replace the report Section 3 numerical enumeration with filter sensitivity and source-dependence evidence.'}
    (OUT/'sensitivity_manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'figure':str(stem.relative_to(ROOT)),'records':counts.sum(axis=1).tolist(),
                      'matched_contexts':context.tolist(),'exclusion_groups':summary.source_groups_tested.tolist()}))


if __name__=='__main__':main()
