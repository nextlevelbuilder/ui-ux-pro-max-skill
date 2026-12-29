"""Runtime CSV cells must not carry leftover escape artifacts or stray whitespace.

Regression for #879: double-escaped quotes in `stacks/javafx.csv` and
`app-interface.csv` produced broken code examples that `validate-csv.py`
could not detect, so the corrupted text reached search results and the gallery.
"""

import csv
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "validate-csv.py").is_file()
)
DATA = REPO / "src" / "ui-ux-pro-max" / "data"

# A backslash directly before a quote or slash is what the double-escaping
# produced; no runtime catalog cell legitimately needs either sequence.
ESCAPE_ARTIFACTS = ('\\"', "\\/")


def read_rows(relative_path):
    with (DATA / relative_path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class CsvCellIntegrityTest(unittest.TestCase):
    def test_no_cell_has_escape_artifacts_or_stray_whitespace(self):
        files = sorted(DATA.rglob("*.csv"))
        self.assertGreater(len(files), 0, "no runtime CSV files found")
        problems = []

        for path in files:
            with path.open(encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle)
                header = next(reader)
                for row_number, row in enumerate(reader, start=2):
                    for column, cell in enumerate(row):
                        name = header[column] if column < len(header) else str(column)
                        location = f"{path.relative_to(DATA)}:{row_number} [{name}]"
                        if cell != cell.strip():
                            problems.append(f"{location}: leading/trailing whitespace: {cell!r}")
                        for artifact in ESCAPE_ARTIFACTS:
                            if artifact in cell:
                                problems.append(f"{location}: escape artifact {artifact!r}: {cell!r}")

        self.assertEqual(problems, [], "malformed CSV cells:\n" + "\n".join(problems))

    def test_repaired_examples_are_valid_source(self):
        javafx = {row["No"]: row for row in read_rows("stacks/javafx.csv")}
        expected = [
            ("8", "Code Good", 'URL view = getClass().getResource("/views/main.fxml"); Parent root = FXMLLoader.load(view);'),
            ("9", "Code Good", 'button.getStyleClass().add("primary-action");'),
            ("20", "Code Good", 'table.setPlaceholder(new Label("No customers match this filter"));'),
            ("22", "Code Good", 'label.textProperty().unbind(); label.setText("Ready");'),
            ("22", "Code Bad", 'label.textProperty().bind(task.messageProperty()); label.setText("Ready");'),
            ("26", "Code Good", 'nameLabel.setLabelFor(nameField); nameField.setPromptText("Jane Doe");'),
            ("26", "Code Bad", 'nameField.setPromptText("Name");'),
            ("42", "Code Bad", 'FXMLLoader.load(getClass().getResource("/views/admin.fxml"));'),
        ]
        for number, column, value in expected:
            self.assertEqual(javafx[number][column], value, f"javafx row {number} {column}")

        app_interface = {row["No"]: row for row in read_rows("app-interface.csv")}
        self.assertEqual(
            app_interface["13"]["Code Example Bad"],
            '<Button title="Save" onPress={submit} /> // no loading',
        )


if __name__ == "__main__":
    unittest.main()
