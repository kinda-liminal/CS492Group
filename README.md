# Pacific Coast Book Store

CS492 group project: a Flask web app for a rare bookstore, with a SQLite database.

## Requirements

- Python 3.12 or newer. On Windows, select "Add python.exe to PATH" in the installer.
- Git
- A GitHub account with access to this repository

## Setup

Do these steps one time, after you get access to the repository.

1. Clone the repository, and go into its folder:
   ```
   git clone https://github.com/kinda-liminal/CS492Group.git
   cd CS492Group
   ```
2. Create a virtual environment. It keeps this project's libraries separate from the rest of your computer:
   - Windows: `python -m venv .venv`
   - macOS or Linux: `python3 -m venv .venv`
3. Activate the virtual environment. Do this every time you open a new terminal for this project:
   - Windows: `.venv\Scripts\activate`
   - macOS or Linux: `source .venv/bin/activate`

   Your prompt starts with `(.venv)` when it is active. If PowerShell blocks the script, run
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` one time, then try again.
4. Install the dependencies: `pip install -r requirements.txt`
5. Create your local database: `flask db upgrade`
6. Make the first Owner account: `flask auth create-owner`

   The command asks for a username, then for a password two times. The app has no sign-up page, so this
   account is the only way in. The command works one time. The Owner makes all other accounts in the app.

## Run

```
flask run
```

Then open http://127.0.0.1:5000 and log in with the Owner account. Press Ctrl+C to stop the server.

## Test

```
pytest
```

All tests must pass before you open a pull request. To run one test file, give its path, for example `pytest tests/test_setup.py`.

## After you pull new changes

Teammates may add libraries or database changes. After each `git pull`, run:

```
pip install -r requirements.txt
flask db upgrade
```

## User notes

### Roles

| Action | Owner | Manager | Employee |
| --- | --- | --- | --- |
| See, search, filter, and sort the inventory | Yes | Yes | Yes |
| Make a sale and print the receipt | Yes | Yes | Yes |
| Add, edit, and remove books | Yes | Yes | No |
| Manage staff accounts | Yes | No | No |

### Log in and log out

- Every page needs a login. The app sends you to the login page if you are not logged in.
- After 5 failed logins, the account is locked for 15 minutes. The Owner can unlock it sooner.
- The app logs you out after 10 minutes with no activity.
- To log out, select the log out button at the top of the page.

### Staff accounts (Owner only)

Select **Staff accounts** at the top of the page. On this page, the Owner can:

- Make a new account with a username, a password, and a role.
- Change the role of an account.
- Unlock a locked account.
- Deactivate an account. A deactivated account cannot log in. You cannot deactivate your own account.

### Inventory

Select **Inventory** at the top of the page to see every book in the store. The list shows 25 books on a page.
Use the page links under the list to see the rest.

- **Search:** Type part of a title or an author's name, or a full ISBN, and select **Search**.
- **Filter:** Select **Filter** to open the menu. You can pick a genre, a minimum and a maximum price, a
  condition, and whether the book is in stock. Then select **Search**. If a price is not a valid number,
  the error shows in the menu and the list is not filtered by price.
- **Sort:** Select **Sort** to open the menu. You can sort by title, author, or price, in ascending or
  descending order. The list sorts as soon as you pick. The list sorts by title when you do not pick one.
- **Clear:** Select **Clear** to take off the search, the filters, and the sort.
- **Add a book:** Select **Add a book**, fill in the boxes, and select **Add book**. The ISBN is optional,
  because many books from before 1970 have none. If you enter one, it must be a valid ISBN-10 or ISBN-13,
  with or without hyphens. The low stock threshold must be a whole number that is 0 or more. If a box has a
  mistake, the error shows next to that box and the book is not saved.
- **Edit a book:** Select **Edit** next to the book, make the change, and select **Save changes**. You cannot
  change the quantity here. If another person saved the same book after you opened it, the app does not save
  your change and asks you to make it again.
- **Remove a book:** Select **Remove** next to the book, then select **Yes, remove it**. A removed book no
  longer shows in the inventory.

### Checkout

Select **Checkout** at the top of the page to make an in-store sale.

1. Add each book to the sale. There are two ways:
   - Type the book's ISBN and select **Add**.
   - Type part of a title or an author's name in the search box and select **Search**. Then select **Add**
     next to the book. The search shows up to 25 books.

   To sell more than one copy of a book, add it again. If the store does not have enough copies, the app
   shows an error and does not add the book.
2. Check the sale. The page shows each book with its price, its quantity, and its line total. Under the list
   are the subtotal, the sales tax (6.5%), and the total. Select **Remove** next to a book to take it out of
   the sale. Select **Start a new sale** to empty the sale.
3. Take the payment, then select **Pay with cash** or **Pay with card**. Card payments go through the card
   terminal. The app saves only the payment method and never a card number.
4. The app saves the sale, lowers the quantity of each book, and shows the receipt. If a book no longer has
   enough copies, the app shows an error and saves no part of the sale.
5. Select **Print receipt** to print it. The receipt shows the store name, the sale ID, the date and time in
   UTC, each book with its quantity and price, the subtotal, the sales tax, the total, and the payment
   method. Select **Start a new sale** for the next customer.

The receipt keeps the price each book sold for, even if the book's price changes later.

### Audit log

The app records each login failure that locks an account, each denied page, each change to a book or a
staff account, and each completed sale in the audit log.

## Database

- The database is the file `instance/bookstore.db`. Each person has their own copy, and Git ignores it.
- To start over with an empty database, delete `instance/bookstore.db`, then run `flask db upgrade` and
  `flask auth create-owner`.
- To change a table, change its model in `bookstore/models/`, then run:
  ```
  flask db migrate -m "describe the change"
  flask db upgrade
  ```
  Commit the new file in `migrations/versions/` with your code.

## Project layout

| Folder | What it holds |
| --- | --- |
| `bookstore/` | The app code |
| `bookstore/models/` | The database tables |
| `bookstore/services/` | The stock update function that every quantity change goes through |
| `bookstore/static/` | The style sheet |
| `bookstore/templates/` | The HTML pages |
| `migrations/` | The database changes |
| `tests/` | The tests |