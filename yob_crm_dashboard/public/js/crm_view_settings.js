(() => {
	const deskOperators = new Map([
		["=", "="],
		["!=", "!="],
		["like", "like"],
		["not like", "not like"],
		["in", "in"],
		["not in", "not in"],
		["is", "is"],
		[">", ">"],
		["<", "<"],
		[">=", ">="],
		["<=", "<="],
		["between", "Between"],
		["timespan", "Timespan"],
		["descendants of (inclusive)", "descendants of (inclusive)"],
	]);

	frappe.ui.form.on("CRM View Settings", {
		async refresh(frm) {
			const editor = frm.get_field("custom_filter_editor");
			if (!editor) return;

			const user = frappe.session.user;
			const canEditPrivateView =
				frm.doc.user === user ||
				user === "Administrator" ||
				frappe.user.has_role("System Manager");
			editor.$wrapper.data("crmFilterGroup")?.clear_filters();
			const $wrapper = editor.$wrapper.removeData("crmFilterGroup").empty();
			if (
				frm.is_new() ||
				!frm.doc.dt ||
				!frm.doc.user ||
				Number(frm.doc.public) ||
				!canEditPrivateView ||
				!frm.has_perm("write")
			) {
				return;
			}

			const $editor = $('<div class="p-3 mb-3">')
				.css({
					backgroundColor: "var(--card-bg)",
					border: "1px solid var(--border-color)",
					borderRadius: "var(--border-radius, 8px)",
				})
				.appendTo($wrapper);
			$('<h6 class="mb-3">').text(__("View Filters")).appendTo($editor);
			try {
				await renderFilterEditor(frm, $editor);
			} catch (error) {
				console.error(error);
				$editor.empty().text(__("Could not load the filter editor."));
			}
		},
	});

	async function renderFilterEditor(frm, $editor) {
		const { dt, name } = frm.doc;
		let formFilters = frm.doc.filters;
		let pendingDocument;
		const $status = $('<p class="text-muted" role="status">')
			.text(__("Loading filters…"))
			.appendTo($editor);
		const original = JSON.parse(formFilters || "{}");
		if (!original || typeof original !== "object" || Array.isArray(original)) {
			$status.text(__("The saved filters are not in the CRM filter format."));
			return;
		}

		await frappe.model.with_doctype(dt);
		const fields = await frappe.xcall("crm.api.doc.get_filterable_fields", { doctype: dt });
		if (!$editor[0].isConnected || frm.doc.name !== name || frm.doc.dt !== dt) return;

		const fieldsByName = new Map(fields.map((field) => [field.fieldname, field]));
		const rows = Object.entries(original).map(([fieldname, filter]) => {
			let [operator, value] = Array.isArray(filter) ? filter : ["=", filter];
			operator = deskOperators.get(String(operator).toLowerCase());
			if (
				fieldsByName.get(fieldname)?.fieldtype === "Check" &&
				["=", "!="].includes(operator)
			) {
				value = Number(value);
			}
			return [dt, fieldname, operator, value];
		});
		if (rows.some(([, fieldname, operator]) => !fieldsByName.has(fieldname) || !operator)) {
			$status.text(__("This view contains saved filters that the Desk editor cannot edit."));
			return;
		}

		const $filters = $("<div>").insertBefore($status);
		const filterGroup = new frappe.ui.FilterGroup({
			parent: $filters,
			doctype: dt,
			on_change: () => {},
		});
		$editor.parent().data("crmFilterGroup", filterGroup);
		await filterGroup.add_filters(rows);
		if (!$editor[0].isConnected) return;

		const initialFilters = new Map(
			filterGroup
				.get_filters()
				.map(([, fieldname, condition, value]) => [
					fieldname,
					JSON.stringify([condition, value]),
				])
		);
		if (initialFilters.size !== rows.length) {
			filterGroup.clear_filters();
			$filters.remove();
			$status.text(__("Some saved filters could not be loaded."));
			return;
		}

		const $footer = $(
			'<div class="d-flex flex-wrap align-items-center justify-content-between pt-3 mt-3">'
		)
			.css({ borderTop: "1px solid var(--border-color)", gap: "8px" })
			.appendTo($editor);
		$status.addClass("mb-0").appendTo($footer);
		const $apply = frappe.ui
			.button({
				label: __("Apply"),
				variant: "solid",
				onclick: async () => {
					if (
						frm.doc.name !== name ||
						frm.doc.dt !== dt ||
						frm.doc.filters !== formFilters
					) {
						$status.text(
							__("The view changed. Reload the form to edit its current filters.")
						);
						return;
					}
					if (
						filterGroup.filters.some(
							(row) => row.field && !filterGroup.is_complete(row)
						)
					) {
						$status.text(__("Complete or remove each filter before applying."));
						return;
					}

					const filters = new Map();
					for (const [
						doctype,
						fieldname,
						condition,
						value,
					] of filterGroup.get_filters()) {
						const operator = condition.toLowerCase();
						const field = fieldsByName.get(fieldname);
						if (doctype !== dt || !field || !deskOperators.has(operator)) {
							$status.text(__("Choose a field and operator supported by CRM."));
							return;
						}
						if (filters.has(fieldname)) {
							$status.text(__("Use one filter per field."));
							return;
						}

						if (initialFilters.get(fieldname) === JSON.stringify([condition, value])) {
							filters.set(fieldname, original[fieldname]);
						} else if (operator === "=") {
							filters.set(
								fieldname,
								field.fieldtype === "Check" ? Boolean(value) : value
							);
						} else {
							const crmOperator = ["like", "not like"].includes(operator)
								? operator.toUpperCase()
								: operator;
							filters.set(fieldname, [crmOperator, value]);
						}
					}

					const updated = JSON.stringify(Object.fromEntries(filters));
					const filtersChanged =
						updated !== JSON.stringify(JSON.parse(formFilters || "{}"));
					if (frm.is_dirty() && pendingDocument !== JSON.stringify(frm.doc)) {
						$status.text(
							__("Save or discard your other form changes before applying filters.")
						);
						return;
					}
					if (!filtersChanged && !pendingDocument) {
						$status.text(__("No filter changes to save."));
						return;
					}
					if (!frappe.ui.form.check_mandatory(frm)) return;

					if (filtersChanged) {
						await frm.set_value("filters", updated);
						formFilters = frm.doc.filters;
					}
					pendingDocument = JSON.stringify(frm.doc);
					$status.text(__("Saving filters…"));
					const showSaveError = () => {
						$status.text(
							__("Filters could not be saved. Review the error and try again.")
						);
					};
					await frm.save(
						"Save",
						(response) => {
							if (response?.exc) {
								showSaveError();
								return;
							}
							frappe.show_alert({
								message: __("Filters saved"),
								indicator: "green",
							});
						},
						$apply,
						showSaveError
					);
				},
			})
			.appendTo($footer);
		$status.empty();
	}
})();
