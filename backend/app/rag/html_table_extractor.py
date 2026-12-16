# HTML table reconstruction module

from bs4 import BeautifulSoup


# Validate rowspan and colspan values
def parse_span(value):

    try:
        span = int(value)

    except (TypeError, ValueError):
        raise ValueError(
            f"Invalid table span: {value}"
        )

    if span < 1 or span > 1000:
        raise ValueError(
            f"Unsupported table span: {span}"
        )

    return span


# Reconstruct merged HTML table cells
def reconstruct_table(table):

    if table.find("table") is not None:
        raise ValueError(
            "Nested table requires manual review"
        )

    rows = [
        row
        for row in table.find_all("tr")
        if row.find_parent("table") is table
    ]

    if not rows:
        raise ValueError("Table contains no rows")

    occupied = {}

    original_cells = []

    rowspan_count = 0

    colspan_count = 0

    # Process original table rows
    for row_index, row in enumerate(rows):

        column_index = 0

        cells = row.find_all(
            ["td", "th"],
            recursive=False
        )

        for cell_index, cell in enumerate(cells):

            # Skip positions occupied by earlier rowspans
            while (
                row_index,
                column_index
            ) in occupied:

                column_index += 1

            rowspan = parse_span(
                cell.get("rowspan", "1")
            )

            colspan = parse_span(
                cell.get("colspan", "1")
            )

            if rowspan > 1:
                rowspan_count += 1

            if colspan > 1:
                colspan_count += 1

            # Prevent spans extending beyond the table
            if row_index + rowspan > len(rows):

                raise ValueError(
                    "Rowspan exceeds table boundaries"
                )

            text = cell.get_text(
                " ",
                strip=True
            )

            # Preserve original cell hyperlinks
            links = [
                {
                    "text": anchor.get_text(
                        " ",
                        strip=True
                    ),
                    "href": anchor.get("href")
                }

                for anchor in cell.find_all(
                    "a",
                    href=True
                )
            ]

            # Preserve original cell information
            cell_data = {
                "cell_id": (
                    f"r{row_index + 1}"
                    f"_c{cell_index + 1}"
                ),
                "text": text,
                "tag": cell.name,
                "source_row": row_index + 1,
                "source_cell": cell_index + 1,
                "source_column": column_index + 1,
                "rowspan": rowspan,
                "colspan": colspan,
                "links": links,
                "is_empty": text == ""
            }

            original_cells.append(cell_data)

            # Expand merged cells into their positions
            for row_offset in range(rowspan):

                for column_offset in range(colspan):

                    position = (
                        row_index + row_offset,
                        column_index + column_offset
                    )

                    if position in occupied:

                        raise ValueError(
                            f"Overlapping table cells: "
                            f"{position}"
                        )

                    occupied[position] = {
                        **cell_data,
                        "expanded_row": position[0] + 1,
                        "expanded_column": position[1] + 1,
                        "inherited_from_rowspan": (
                            row_offset > 0
                        ),
                        "inherited_from_colspan": (
                            column_offset > 0
                        )
                    }

            column_index += colspan

    if not occupied:
        raise ValueError("Table contains no cells")

    # Determine reconstructed table width
    total_columns = max(
        column
        for _, column in occupied
    ) + 1

    expanded_grid = []

    text_grid = []

    incomplete_rows = []

    empty_positions = []

    missing_positions = []

    # Build the rectangular table grid
    for row_index in range(len(rows)):

        expanded_row = []

        text_row = []

        row_has_missing_cells = False

        for column_index in range(total_columns):

            cell = occupied.get(
                (row_index, column_index)
            )

            if cell is None:

                expanded_row.append(None)

                text_row.append(None)

                missing_positions.append({
                    "row": row_index + 1,
                    "column": column_index + 1
                })

                row_has_missing_cells = True

            else:

                expanded_row.append(cell)

                text_row.append(cell["text"])

                if cell["is_empty"]:

                    empty_positions.append({
                        "row": row_index + 1,
                        "column": column_index + 1
                    })

        if row_has_missing_cells:

            incomplete_rows.append(
                row_index + 1
            )

        expanded_grid.append(expanded_row)

        text_grid.append(text_row)

    # Validate original cell coverage
    expected_positions = sum(
        cell["rowspan"] * cell["colspan"]
        for cell in original_cells
    )

    if len(occupied) != expected_positions:

        raise ValueError(
            "Table cell coverage validation failed"
        )

    # Validate reconstructed cell references
    source_cells = {
        cell["cell_id"]: cell
        for cell in original_cells
    }

    for row in expanded_grid:

        for cell in row:

            if cell is None:
                continue

            original = source_cells[
                cell["cell_id"]
            ]

            if cell["text"] != original["text"]:

                raise ValueError(
                    "Original cell text changed"
                )

    # Preserve the preceding table heading
    heading = table.find_previous(
        ["h1", "h2", "h3", "h4", "h5", "h6"]
    )

    heading_text = (
        heading.get_text(" ", strip=True)
        if heading else None
    )

    # Identify possible column header rows
    header_rows = []

    for row_index, row in enumerate(expanded_grid):

        available_cells = [
            cell
            for cell in row
            if cell is not None
        ]

        if (
            available_cells
            and len(available_cells) == total_columns
            and all(
                cell["tag"] == "th"
                for cell in available_cells
            )
        ):

            header_rows.append(row_index + 1)

        else:
            break

    # Preserve multi-level header context
    column_headers = []

    for column_index in range(total_columns):

        header_path = []

        for row_number in header_rows:

            cell = expanded_grid[
                row_number - 1
            ][column_index]

            if cell is not None:

                header_text = cell["text"]

                if (
                    header_text
                    and (
                        not header_path
                        or header_path[-1] != header_text
                    )
                ):

                    header_path.append(header_text)

        column_headers.append({
            "column": column_index + 1,
            "header_path": header_path
        })

    # Record structural review flags
    review_flags = []

    if incomplete_rows:

        review_flags.append(
            "INCOMPLETE_ROWS"
        )

    if empty_positions:

        review_flags.append(
            "EMPTY_CELL_VALUES"
        )

    if not header_rows:

        review_flags.append(
            "HEADER_INTERPRETATION_REQUIRED"
        )

    # Return reconstructed table and provenance
    return {
        "heading": heading_text,
        "table_id": table.get("id"),
        "table_classes": table.get("class", []),
        "row_count": len(rows),
        "column_count": total_columns,
        "original_cell_count": len(original_cells),
        "expanded_cell_count": len(occupied),
        "rowspan_count": rowspan_count,
        "colspan_count": colspan_count,
        "original_cells": original_cells,
        "expanded_grid": expanded_grid,
        "text_grid": text_grid,
        "header_rows": header_rows,
        "column_headers": column_headers,
        "incomplete_rows": incomplete_rows,
        "empty_positions": empty_positions,
        "missing_positions": missing_positions,
        "review_flags": review_flags,
        "structural_validation_status": "PASS",
        "verification_status": "PENDING",
        "retrieval_eligible": False,
        "requires_semantic_review": True
    }


# Extract and reconstruct all HTML tables
def extract_html_tables(soup):

    reconstructed_tables = []

    for table_index, table in enumerate(
        soup.find_all("table"),
        1
    ):

        result = reconstruct_table(table)

        result["table_index"] = table_index

        reconstructed_tables.append(result)

    return reconstructed_tables


# Reconstruct tables directly from HTML content
def reconstruct_html_tables(html_content):

    soup = BeautifulSoup(
        html_content,
        "html.parser"
    )

    return extract_html_tables(soup)