% Dynamic facts (will be updated from Python)
:- dynamic age/1.
:- dynamic income/1.
:- dynamic criminal_record/1.

% Loan Eligibility Rule
eligible_for_loan :-
    age(A), A >= 21,
    income(I), I >= 25000,
    criminal_record(no).

% Bail Eligibility Rule
eligible_for_bail :-
    criminal_record(no).