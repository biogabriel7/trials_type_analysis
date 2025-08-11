#!/usr/bin/env python3
"""
Cell Therapy Trials - Exploratory Data Analysis

This script performs comprehensive exploratory data analysis of cell therapy trials,
focusing on comparing successful (Phase 3+) vs unsuccessful trials.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import warnings
from typing import Dict, List, Tuple

warnings.filterwarnings('ignore')

# Set style for visualizations
plt.style.use('default')
sns.set_palette("husl")

class CellTherapyExplorer:
    """
    Comprehensive exploratory analysis for cell therapy trials
    """
    
    def __init__(self, data_path: str = None):
        """
        Initialize the explorer with data
        
        Args:
            data_path: Path to cell therapy dataset
        """
        if data_path is None:
            data_path = "../data/trial_type_subsets/als_cell_therapy_trials.csv"
        
        self.data_path = data_path
        self.df = None
        self.success_df = None
        self.failure_df = None
        self.results_dir = Path("../results")
        self.viz_dir = Path("../visualizations")
        
        # Create output directories
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.viz_dir.mkdir(parents=True, exist_ok=True)
        (self.viz_dir / "comparison_plots").mkdir(exist_ok=True)
        (self.viz_dir / "distributions").mkdir(exist_ok=True)
    
    def load_data(self):
        """Load and validate the dataset"""
        print("Loading cell therapy trials dataset...")
        
        try:
            self.df = pd.read_csv(self.data_path)
            print(f"✅ Loaded {len(self.df)} cell therapy trials")
            
            # Validate required columns
            if 'reached_phase_3_plus' not in self.df.columns:
                raise ValueError("Target column 'reached_phase_3_plus' not found")
            
            # Split into success/failure groups
            self.success_df = self.df[self.df['reached_phase_3_plus'] == 1].copy()
            self.failure_df = self.df[self.df['reached_phase_3_plus'] == 0].copy()
            
            print(f"   Successful trials: {len(self.success_df)} ({len(self.success_df)/len(self.df)*100:.1f}%)")
            print(f"   Failed trials: {len(self.failure_df)} ({len(self.failure_df)/len(self.df)*100:.1f}%)")
            
        except Exception as e:
            print(f"❌ Error loading data: {e}")
            raise
    
    def basic_statistics(self):
        """Generate basic descriptive statistics"""
        print("\n" + "="*60)
        print("BASIC STATISTICS")
        print("="*60)
        
        stats = {
            'Total Trials': len(self.df),
            'Successful Trials': len(self.success_df),
            'Failed Trials': len(self.failure_df),
            'Success Rate': f"{len(self.success_df)/len(self.df)*100:.1f}%",
            'Features': len(self.df.columns),
            'Missing Data Points': self.df.isnull().sum().sum(),
            'Complete Cases': len(self.df.dropna())
        }
        
        for key, value in stats.items():
            print(f"{key:.<25} {value}")
        
        # Save basic statistics
        stats_df = pd.DataFrame([stats])
        stats_df.to_csv(self.results_dir / "basic_statistics.csv", index=False)
        
        return stats
    
    def success_trial_profiles(self):
        """Detailed analysis of the 5 successful trials"""
        print("\n" + "="*60)
        print("SUCCESSFUL TRIAL PROFILES")
        print("="*60)
        
        if len(self.success_df) == 0:
            print("No successful trials found!")
            return
        
        # Select key columns for profiling
        profile_cols = [
            'trial_id', 'trial_title', 'phase', 'study_design', 'num_arms',
            'control_type', 'blinding', 'is_multicenter', 'study_duration_weeks',
            'min_alsfrs_r_score', 'min_fvc_percent', 'primary_endpoint_category',
            'measures_alsfrs_r', 'Trial Status', 'Trial Region'
        ]
        
        available_cols = [col for col in profile_cols if col in self.success_df.columns]
        
        print(f"\\nDetailed profiles of {len(self.success_df)} successful trials:")
        print("-" * 80)
        
        for i, (idx, trial) in enumerate(self.success_df.iterrows(), 1):
            print(f"\\nTRIAL {i}:")
            for col in available_cols:
                value = trial[col]
                if pd.isna(value):
                    value = "Not specified"
                print(f"  {col:.<30} {value}")
        
        # Save detailed profiles
        profiles = self.success_df[available_cols].copy()
        profiles.to_csv(self.results_dir / "successful_trial_profiles.csv", index=False)
    
    def missing_data_analysis(self):
        """Analyze missing data patterns"""
        print("\\n" + "="*60)
        print("MISSING DATA ANALYSIS")
        print("="*60)
        
        # Calculate missingness by column
        missing_stats = pd.DataFrame({
            'Column': self.df.columns,
            'Missing_Count': self.df.isnull().sum(),
            'Missing_Percent': (self.df.isnull().sum() / len(self.df) * 100).round(1)
        })
        
        missing_stats = missing_stats[missing_stats['Missing_Count'] > 0]
        missing_stats = missing_stats.sort_values('Missing_Count', ascending=False)
        
        print(f"Columns with missing data: {len(missing_stats)}")
        print("\\nTop 20 columns with missing data:")
        print(missing_stats.head(20).to_string(index=False))
        
        # Save missing data analysis
        missing_stats.to_csv(self.results_dir / "missing_data_analysis.csv", index=False)
        
        # Visualize missing data pattern
        plt.figure(figsize=(12, 8))
        
        if len(missing_stats) > 0:
            top_missing = missing_stats.head(20)
            plt.barh(range(len(top_missing)), top_missing['Missing_Percent'])
            plt.yticks(range(len(top_missing)), top_missing['Column'])
            plt.xlabel('Missing Percentage (%)')
            plt.title('Top 20 Features by Missing Data Percentage')
            plt.gca().invert_yaxis()
            
            # Add value labels
            for i, v in enumerate(top_missing['Missing_Percent']):
                plt.text(v + 0.5, i, f'{v}%', va='center')
        
        plt.tight_layout()
        plt.savefig(self.viz_dir / "distributions" / "missing_data_pattern.png", dpi=300, bbox_inches='tight')
        plt.close()
        
        return missing_stats
    
    def feature_distributions(self):
        """Analyze feature distributions by success/failure"""
        print("\\nAnalyzing feature distributions...")
        
        # Identify numeric and categorical columns
        numeric_cols = self.df.select_dtypes(include=[np.number]).columns.tolist()
        categorical_cols = self.df.select_dtypes(include=['object', 'bool']).columns.tolist()
        
        # Remove target variable and ID columns
        numeric_cols = [col for col in numeric_cols if col not in ['reached_phase_3_plus', 'trial_id']]
        categorical_cols = [col for col in categorical_cols if col not in ['trial_id', 'trial_title', 'specific_interventions']]
        
        print(f"Analyzing {len(numeric_cols)} numeric and {len(categorical_cols)} categorical features...")
        
        # Plot distributions for top numeric features
        self._plot_numeric_distributions(numeric_cols[:12])  # Top 12 numeric features
        
        # Plot distributions for top categorical features
        self._plot_categorical_distributions(categorical_cols[:12])  # Top 12 categorical features
    
    def _plot_numeric_distributions(self, numeric_cols):
        """Plot distributions of numeric features"""
        if not numeric_cols:
            return
        
        n_cols = min(4, len(numeric_cols))
        n_rows = (len(numeric_cols) + n_cols - 1) // n_cols
        
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(20, 5*n_rows))
        if n_rows == 1:
            axes = [axes] if n_cols == 1 else axes
        else:
            axes = axes.flatten()
        
        for i, col in enumerate(numeric_cols):
            if i >= len(axes):
                break
                
            ax = axes[i]
            
            # Plot distributions for both groups
            success_data = self.success_df[col].dropna()
            failure_data = self.failure_df[col].dropna()
            
            if len(success_data) > 0:
                ax.hist(success_data, bins=10, alpha=0.7, label=f'Success (n={len(success_data)})', color='green')
            if len(failure_data) > 0:
                ax.hist(failure_data, bins=10, alpha=0.7, label=f'Failure (n={len(failure_data)})', color='red')
            
            ax.set_title(f'{col}')
            ax.set_xlabel(col)
            ax.set_ylabel('Frequency')
            ax.legend()
            ax.grid(True, alpha=0.3)
        
        # Hide empty subplots
        for i in range(len(numeric_cols), len(axes)):
            axes[i].set_visible(False)
        
        plt.tight_layout()
        plt.savefig(self.viz_dir / "distributions" / "numeric_distributions.png", dpi=300, bbox_inches='tight')
        plt.close()
    
    def _plot_categorical_distributions(self, categorical_cols):
        """Plot distributions of categorical features"""
        if not categorical_cols:
            return
        
        n_cols = min(3, len(categorical_cols))
        n_rows = (len(categorical_cols) + n_cols - 1) // n_cols
        
        fig, axes = plt.subplots(n_rows, n_cols, figsize=(15, 5*n_rows))
        if n_rows == 1:
            axes = [axes] if n_cols == 1 else axes
        else:
            axes = axes.flatten()
        
        for i, col in enumerate(categorical_cols):
            if i >= len(axes):
                break
                
            ax = axes[i]
            
            # Create crosstab
            if col in self.df.columns and not self.df[col].isna().all():
                crosstab = pd.crosstab(self.df[col], self.df['reached_phase_3_plus'], margins=False)
                
                if len(crosstab) > 0:
                    crosstab_pct = crosstab.div(crosstab.sum(axis=1), axis=0) * 100
                    
                    crosstab_pct.plot(kind='bar', ax=ax, stacked=True, 
                                    color=['red', 'green'], alpha=0.7)
                    ax.set_title(f'{col}')
                    ax.set_xlabel('')
                    ax.set_ylabel('Percentage')
                    ax.legend(['Failure', 'Success'])
                    ax.tick_params(axis='x', rotation=45)
            
        # Hide empty subplots
        for i in range(len(categorical_cols), len(axes)):
            axes[i].set_visible(False)
        
        plt.tight_layout()
        plt.savefig(self.viz_dir / "distributions" / "categorical_distributions.png", dpi=300, bbox_inches='tight')
        plt.close()
    
    def generate_summary_report(self):
        """Generate comprehensive summary report"""
        print("\\n" + "="*60)
        print("GENERATING SUMMARY REPORT")
        print("="*60)
        
        report_lines = [
            "# Cell Therapy Trials - Exploratory Analysis Report",
            f"**Generated on:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "## Dataset Overview",
            f"- **Total Trials:** {len(self.df)}",
            f"- **Successful Trials:** {len(self.success_df)} ({len(self.success_df)/len(self.df)*100:.1f}%)",
            f"- **Failed Trials:** {len(self.failure_df)} ({len(self.failure_df)/len(self.df)*100:.1f}%)",
            f"- **Features:** {len(self.df.columns)}",
            "",
            "## Key Findings",
            "",
            "### Success Rate Analysis",
            f"The success rate for cell therapy trials is {len(self.success_df)/len(self.df)*100:.1f}%, ",
            f"which is {('higher' if len(self.success_df)/len(self.df) > 0.067 else 'lower')} than the overall ALS trial success rate of 6.7%.",
            "",
            "### Data Quality",
            f"- **Complete cases:** {len(self.df.dropna())} out of {len(self.df)} ({len(self.df.dropna())/len(self.df)*100:.1f}%)",
            f"- **Total missing values:** {self.df.isnull().sum().sum()}",
            "",
            "## Next Steps",
            "1. Perform statistical comparisons between success/failure groups",
            "2. Identify key differentiating features",
            "3. Build predictive model specific to cell therapy",
            "4. Generate actionable recommendations",
            "",
            "---",
            "*This report was generated automatically by the Cell Therapy Explorer*"
        ]
        
        # Save report
        report_path = self.results_dir / "exploratory_analysis_report.md"
        with open(report_path, 'w') as f:
            f.write("\\n".join(report_lines))
        
        print(f"✅ Summary report saved to: {report_path}")
        
        # Print summary to console
        print("\\n" + "="*60)
        print("EXPLORATION COMPLETE")
        print("="*60)
        print(f"📊 Analyzed {len(self.df)} cell therapy trials")
        print(f"📈 Success rate: {len(self.success_df)/len(self.df)*100:.1f}%")
        print(f"📁 Results saved to: {self.results_dir}")
        print(f"📊 Visualizations saved to: {self.viz_dir}")
    
    def run_full_analysis(self):
        """Run complete exploratory analysis"""
        print("🔬 Starting Cell Therapy Trials Exploratory Analysis")
        print("=" * 60)
        
        # Load and validate data
        self.load_data()
        
        # Run analysis components
        self.basic_statistics()
        self.success_trial_profiles()
        self.missing_data_analysis()
        self.feature_distributions()
        
        # Generate summary
        self.generate_summary_report()
        
        print("\\n🎉 Exploratory analysis complete!")
        return self

def main():
    """Main execution function"""
    explorer = CellTherapyExplorer()
    explorer.run_full_analysis()

if __name__ == "__main__":
    main()