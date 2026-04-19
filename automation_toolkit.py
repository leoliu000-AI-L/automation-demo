"""
File Automation Toolkit - Automate repetitive file tasks
Author: Leo
GitHub: https://github.com/leoliu000-AI-L/automation-demo
"""

import os
import shutil
import json
import csv
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import logging
import hashlib
import zipfile
import schedule
import time
from dataclasses import dataclass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@dataclass
class FileReport:
    """Report of file operations"""
    total_files: int
    moved_files: int
    duplicates_found: int
    space_saved: int  # in bytes
    operations: List[str]


class FileOrganizer:
    """Automatically organize files by type, date, or custom rules"""
    
    def __init__(self, source_dir: str, target_dir: str = None):
        self.source_dir = Path(source_dir)
        self.target_dir = Path(target_dir) if target_dir else self.source_dir / "Organized"
        self.report = FileReport(0, 0, 0, 0, [])
        self.duplicates = []
        
        # File type mappings
        self.file_types = {
            'Images': ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp'],
            'Documents': ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt'],
            'Spreadsheets': ['.xls', '.xlsx', '.csv', '.ods'],
            'Presentations': ['.ppt', '.pptx', '.odp'],
            'Videos': ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.mkv'],
            'Audio': ['.mp3', '.wav', '.ogg', '.flac', '.aac'],
            'Archives': ['.zip', '.rar', '.7z', '.tar', '.gz'],
            'Code': ['.py', '.js', '.html', '.css', '.java', '.cpp', '.c', '.h'],
            'Data': ['.json', '.xml', '.sql', '.db', '.sqlite']
        }
    
    def scan_files(self) -> List[Path]:
        """Scan directory for files"""
        files = []
        for item in self.source_dir.rglob('*'):
            if item.is_file():
                files.append(item)
        
        self.report.total_files = len(files)
        logger.info(f"Found {len(files)} files in {self.source_dir}")
        return files
    
    def organize_by_type(self) -> FileReport:
        """Organize files into folders by type"""
        logger.info("Organizing files by type...")
        
        files = self.scan_files()
        moved = 0
        
        for file_path in files:
            # Skip if already in organized folder
            if self.target_dir in file_path.parents:
                continue
            
            # Determine file type
            file_ext = file_path.suffix.lower()
            target_folder = 'Other'
            
            for folder, extensions in self.file_types.items():
                if file_ext in extensions:
                    target_folder = folder
                    break
            
            # Create target folder
            target_path = self.target_dir / target_folder
            target_path.mkdir(parents=True, exist_ok=True)
            
            # Move file
            new_path = target_path / file_path.name
            
            # Handle duplicates
            counter = 1
            while new_path.exists():
                name = file_path.stem
                new_path = target_path / f"{name}_{counter}{file_ext}"
                counter += 1
            
            try:
                shutil.move(str(file_path), str(new_path))
                moved += 1
                self.report.operations.append(f"Moved {file_path.name} → {target_folder}/")
            except Exception as e:
                logger.error(f"Failed to move {file_path}: {e}")
        
        self.report.moved_files = moved
        logger.info(f"Moved {moved} files")
        return self.report
    
    def organize_by_date(self) -> FileReport:
        """Organize files by modification date"""
        logger.info("Organizing files by date...")
        
        files = self.scan_files()
        moved = 0
        
        for file_path in files:
            # Skip if already in organized folder
            if self.target_dir in file_path.parents:
                continue
            
            # Get modification date
            mod_time = datetime.fromtimestamp(file_path.stat().st_mtime)
            date_folder = mod_time.strftime("%Y-%m")
            
            # Create target folder
            target_path = self.target_dir / date_folder
            target_path.mkdir(parents=True, exist_ok=True)
            
            # Move file
            new_path = target_path / file_path.name
            
            # Handle duplicates
            counter = 1
            while new_path.exists():
                name = file_path.stem
                new_path = target_path / f"{name}_{counter}{file_path.suffix}"
                counter += 1
            
            try:
                shutil.move(str(file_path), str(new_path))
                moved += 1
                self.report.operations.append(f"Moved {file_path.name} → {date_folder}/")
            except Exception as e:
                logger.error(f"Failed to move {file_path}: {e}")
        
        self.report.moved_files = moved
        logger.info(f"Moved {moved} files")
        return self.report
    
    def find_duplicates(self) -> List[Tuple[str, str]]:
        """Find duplicate files by content hash"""
        logger.info("Finding duplicate files...")
        
        files = self.scan_files()
        hash_dict = {}
        duplicates = []
        
        for file_path in files:
            try:
                # Calculate file hash
                hasher = hashlib.md5()
                with open(file_path, 'rb') as f:
                    for chunk in iter(lambda: f.read(4096), b""):
                        hasher.update(chunk)
                file_hash = hasher.hexdigest()
                
                if file_hash in hash_dict:
                    duplicates.append((str(file_path), str(hash_dict[file_hash])))
                    logger.info(f"Duplicate found: {file_path.name}")
                else:
                    hash_dict[file_hash] = file_path
                    
            except Exception as e:
                logger.error(f"Error processing {file_path}: {e}")
        
        self.duplicates = duplicates
        self.report.duplicates_found = len(duplicates)
        logger.info(f"Found {len(duplicates)} duplicate pairs")
        return duplicates
    
    def remove_duplicates(self, keep: str = 'newest') -> int:
        """Remove duplicate files"""
        if not self.duplicates:
            self.find_duplicates()
        
        removed = 0
        space_saved = 0
        
        for file1, file2 in self.duplicates:
            path1, path2 = Path(file1), Path(file2)
            
            if not path1.exists() or not path2.exists():
                continue
            
            # Decide which to keep
            if keep == 'newest':
                keep_path = path1 if path1.stat().st_mtime > path2.stat().st_mtime else path2
            elif keep == 'oldest':
                keep_path = path1 if path1.stat().st_mtime < path2.stat().st_mtime else path2
            else:  # 'first'
                keep_path = path1
            
            remove_path = path2 if keep_path == path1 else path1
            
            try:
                file_size = remove_path.stat().st_size
                remove_path.unlink()
                removed += 1
                space_saved += file_size
                self.report.operations.append(f"Removed duplicate: {remove_path.name}")
                logger.info(f"Removed duplicate: {remove_path.name}")
            except Exception as e:
                logger.error(f"Failed to remove {remove_path}: {e}")
        
        self.report.space_saved = space_saved
        logger.info(f"Removed {removed} duplicates, saved {space_saved/1024:.1f} KB")
        return removed


class ReportGenerator:
    """Generate automated reports from data files"""
    
    def __init__(self, data_dir: str):
        self.data_dir = Path(data_dir)
        self.reports_dir = Path(data_dir) / "Reports"
        self.reports_dir.mkdir(exist_ok=True)
    
    def generate_summary_report(self, output_format: str = 'html') -> str:
        """Generate summary report from all CSV/Excel files"""
        logger.info("Generating summary report...")
        
        all_data = []
        files_processed = 0
        
        # Find all data files
        for file_path in self.data_dir.rglob('*'):
            if file_path.suffix.lower() in ['.csv', '.xlsx', '.xls']:
                try:
                    if file_path.suffix.lower() == '.csv':
                        df = pd.read_csv(file_path)
                    else:
                        df = pd.read_excel(file_path)
                    
                    df['_source_file'] = file_path.name
                    all_data.append(df)
                    files_processed += 1
                    logger.info(f"Processed: {file_path.name} ({len(df)} rows)")
                    
                except Exception as e:
                    logger.error(f"Error processing {file_path}: {e}")
        
        if not all_data:
            logger.warning("No data files found")
            return None
        
        # Combine all data
        combined_df = pd.concat(all_data, ignore_index=True)
        
        # Generate statistics
        stats = {
            'files_processed': files_processed,
            'total_rows': len(combined_df),
            'columns': list(combined_df.columns),
            'numeric_summary': {},
            'categorical_summary': {}
        }
        
        # Numeric columns
        numeric_cols = combined_df.select_dtypes(include=['number']).columns
        for col in numeric_cols:
            stats['numeric_summary'][col] = {
                'mean': combined_df[col].mean(),
                'median': combined_df[col].median(),
                'min': combined_df[col].min(),
                'max': combined_df[col].max(),
                'std': combined_df[col].std()
            }
        
        # Categorical columns
        cat_cols = combined_df.select_dtypes(include=['object']).columns
        for col in cat_cols:
            stats['categorical_summary'][col] = {
                'unique_values': combined_df[col].nunique(),
                'most_common': combined_df[col].value_counts().head(5).to_dict()
            }
        
        # Export report
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        if output_format == 'html':
            report_path = self.reports_dir / f"summary_report_{timestamp}.html"
            self._generate_html_report(combined_df, stats, report_path)
        elif output_format == 'json':
            report_path = self.reports_dir / f"summary_report_{timestamp}.json"
            with open(report_path, 'w') as f:
                json.dump(stats, f, indent=2, default=str)
        else:  # csv
            report_path = self.reports_dir / f"summary_report_{timestamp}.csv"
            combined_df.to_csv(report_path, index=False)
        
        logger.info(f"Report saved to {report_path}")
        return str(report_path)
    
    def _generate_html_report(self, df: pd.DataFrame, stats: Dict, output_path: Path):
        """Generate HTML report with styling"""
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Data Summary Report</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
                .stats {{ background: #f8f9fa; padding: 20px; border-radius: 5px; margin: 20px 0; }}
                .stats-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; }}
                .stat-box {{ background: white; padding: 15px; border-radius: 5px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
                .stat-value {{ font-size: 24px; font-weight: bold; color: #3498db; }}
                table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
                th, td {{ padding: 12px; text-align: left; border-bottom: 1px solid #ddd; }}
                th {{ background-color: #3498db; color: white; }}
                tr:hover {{ background-color: #f5f5f5; }}
            </style>
        </head>
        <body>
            <h1>📊 Data Summary Report</h1>
            <p>Generated on: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
            
            <div class="stats">
                <h2>Summary Statistics</h2>
                <div class="stats-grid">
                    <div class="stat-box">
                        <div class="stat-value">{stats['files_processed']}</div>
                        <div>Files Processed</div>
                    </div>
                    <div class="stat-box">
                        <div class="stat-value">{stats['total_rows']:,}</div>
                        <div>Total Rows</div>
                    </div>
                    <div class="stat-box">
                        <div class="stat-value">{len(stats['columns'])}</div>
                        <div>Columns</div>
                    </div>
                </div>
            </div>
            
            <h2>Numeric Summary</h2>
            <table>
                <tr>
                    <th>Column</th>
                    <th>Mean</th>
                    <th>Median</th>
                    <th>Min</th>
                    <th>Max</th>
                </tr>
        """
        
        for col, values in stats['numeric_summary'].items():
            html_content += f"""
                <tr>
                    <td>{col}</td>
                    <td>{values['mean']:.2f}</td>
                    <td>{values['median']:.2f}</td>
                    <td>{values['min']:.2f}</td>
                    <td>{values['max']:.2f}</td>
                </tr>
            """
        
        html_content += """
            </table>
            
            <h2>Data Preview</h2>
            <table>
                <tr>
        """
        
        # Add column headers
        for col in df.columns[:10]:  # Limit to first 10 columns
            html_content += f"<th>{col}</th>"
        
        html_content += "</tr>"
        
        # Add data rows (first 10)
        for _, row in df.head(10).iterrows():
            html_content += "<tr>"
            for col in df.columns[:10]:
                html_content += f"<td>{row[col]}</td>"
            html_content += "</tr>"
        
        html_content += """
            </table>
        </body>
        </html>
        """
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)


def demo_organizer():
    """Demo the file organizer"""
    print("📁 File Organizer Demo")
    print("-" * 40)
    
    # Create demo directory with sample files
    demo_dir = Path("demo_files")
    demo_dir.mkdir(exist_ok=True)
    
    # Create sample files
    sample_files = [
        "report.pdf",
        "photo.jpg",
        "data.csv",
        "notes.txt",
        "presentation.pptx",
        "budget.xlsx",
        "video.mp4",
        "script.py",
        "backup.zip",
        "audio.mp3"
    ]
    
    for file_name in sample_files:
        (demo_dir / file_name).write_text(f"Sample content for {file_name}")
    
    # Run organizer
    organizer = FileOrganizer(demo_dir)
    report = organizer.organize_by_type()
    
    print(f"\n📊 Organization Report:")
    print(f"Total files: {report.total_files}")
    print(f"Moved files: {report.moved_files}")
    print(f"Operations: {len(report.operations)}")
    
    # Show organized structure
    print(f"\n📁 Organized structure:")
    for folder in demo_dir.iterdir():
        if folder.is_dir():
            files = list(folder.glob('*'))
            print(f"  {folder.name}/ ({len(files)} files)")


def demo_report_generator():
    """Demo the report generator"""
    print("\n📊 Report Generator Demo")
    print("-" * 40)
    
    # Create demo data
    demo_data = {
        'Name': ['Alice', 'Bob', 'Charlie', 'David', 'Eve'],
        'Age': [25, 30, 35, 28, 32],
        'Salary': [50000, 60000, 70000, 55000, 65000],
        'Department': ['IT', 'HR', 'IT', 'Finance', 'HR']
    }
    
    df = pd.DataFrame(demo_data)
    
    # Save demo data
    demo_dir = Path("demo_data")
    demo_dir.mkdir(exist_ok=True)
    df.to_csv(demo_dir / "employees.csv", index=False)
    
    # Generate report
    generator = ReportGenerator(demo_dir)
    report_path = generator.generate_summary_report(output_format='html')
    
    print(f"Report generated: {report_path}")


if __name__ == "__main__":
    # Run demos
    demo_organizer()
    demo_report_generator()
    
    print("\n✅ Automation demos complete!")
    print("Check the generated files:")
    print("  - demo_files/ (organized files)")
    print("  - demo_data/Reports/ (summary report)")
