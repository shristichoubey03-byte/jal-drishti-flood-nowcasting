from django.core.management.base import BaseCommand
from nowcasting.ml_model import FloodRiskMLModel

class Command(BaseCommand):
    help = 'Trains the Random Forest flood risk model and outputs performance metrics.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=================================================="))
        self.stdout.write(self.style.NOTICE("  JAL DRISHTI -- ML FLOOD RISK MODEL TRAINER      "))
        self.stdout.write(self.style.NOTICE("=================================================="))
        self.stdout.write(self.style.WARNING("TRAINING DATA STATUS: SYNTHETIC / CALIBRATED PROTOTYPE"))
        self.stdout.write(self.style.NOTICE("DISCLAIMER: Prototype ML model -- performance depends on availability and quality of labelled historical flood data.\n"))

        self.stdout.write("1. Generating physics-calibrated synthetic training set (1,200 samples)...")
        results = FloodRiskMLModel.train_and_save_model()

        self.stdout.write(self.style.SUCCESS(f"[OK] Model Training Completed with Test Accuracy: {results['accuracy'] * 100:.2f}%\n"))

        self.stdout.write(self.style.NOTICE("Classification Report:"))
        report = results['classification_report']
        for cls_name in ['SAFE', 'LOW', 'MODERATE', 'HIGH']:
            if cls_name in report:
                metrics = report[cls_name]
                p = metrics['precision'] * 100
                r = metrics['recall'] * 100
                f1 = metrics['f1-score'] * 100
                support = metrics['support']
                self.stdout.write(f"  * Class {cls_name:<10}: Precision={p:.1f}%, Recall={r:.1f}%, F1={f1:.1f}% (Support: {support})")

        self.stdout.write(self.style.NOTICE("\nFeature Importance Ranking:"))
        for feat, imp in results['feature_importances'].items():
            self.stdout.write(f"  * {feat:<30}: {imp * 100:.2f}%")

        self.stdout.write(self.style.SUCCESS("\n[OK] Trained model saved to: nowcasting/risk_model.joblib"))
