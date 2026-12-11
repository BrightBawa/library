// Runs once the form's fields exist (WebForm.make calls frappe.init_client_script).
// Books are listed for the category chosen; only categories that can be requested are offered.
frappe.init_client_script = () => {
	const form = frappe.web_form;
	let books_by_category = {};

	const set_books = (category) => {
		form.set_value("book", "");
		form.fields_dict.book.set_data(books_by_category[category] || []);
	};

	frappe.call({ method: "library.api.book_request.form_options" }).then((r) => {
		const options = r.message || {};
		books_by_category = options.books || {};
		form.fields_dict.category.set_data(options.categories || []);
		set_books(form.get_value("category"));
	});

	form.on("category", (field, value) => set_books(value));
};
