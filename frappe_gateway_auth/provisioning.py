import requests

import frappe

from frappe_gateway_auth.roles import sync_roles


def provision_user(uuid, settings):
	"""Fetch user profile from the upstream service and create a shadow Frappe user.

	Returns the email (Frappe user name) of the newly created user.
	Handles concurrent first-request races via DuplicateEntryError fallback.
	"""
	profile = fetch_userprofile(uuid, settings.userprofile_url)

	try:
		user = _create_user(uuid, profile)
		sync_roles(user.name, profile.get("roles", []))
		frappe.db.commit()
		return user.name
	except frappe.DuplicateEntryError:
		frappe.db.rollback()
		email = frappe.db.get_value("User", {"username": uuid}, "name")
		if email:
			return email
		frappe.throw("Failed to provision user", frappe.AuthenticationError)


def fetch_userprofile(uuid, userprofile_url):
	"""Call the internal /userprofile service to get full user data.

	Fails closed on any non-200 response — no partial user records.
	"""
	url = userprofile_url.rstrip("/")
	try:
		resp = requests.get(f"{url}/{uuid}", timeout=5)
	except requests.RequestException as e:
		frappe.log_error(
			title="Gateway Auth: userprofile request failed",
			message=str(e),
		)
		frappe.throw("Unable to fetch user profile", frappe.AuthenticationError)

	if resp.status_code != 200:
		frappe.log_error(
			title="Gateway Auth: userprofile returned non-200",
			message=f"UUID: {uuid}, Status: {resp.status_code}, Body: {resp.text[:500]}",
		)
		frappe.throw("Unable to fetch user profile", frappe.AuthenticationError)

	data = resp.json()

	if not data.get("email"):
		frappe.throw("User profile missing email", frappe.AuthenticationError)

	return data


def _create_user(uuid, profile):
	"""Create a shadow Website User in Frappe from the upstream profile."""
	user = frappe.new_doc("User")
	user.email = profile["email"]
	user.first_name = profile.get("first_name") or profile.get("full_name", "").split(" ")[0] or "User"
	user.last_name = profile.get("last_name", "")
	user.full_name = profile.get("full_name", user.first_name)
	user.username = uuid
	user.user_type = "Website User"
	user.enabled = 1
	user.send_welcome_email = 0
	user.flags.ignore_permissions = True
	user.flags.no_welcome_mail = True
	user.insert(ignore_permissions=True)
	return user
