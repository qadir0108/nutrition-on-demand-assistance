Feature: Admission to treatment by MUAC screening
  As a nutrition site enumerator
  I want the system to place a screened child in the right programme
  So that each child gets the treatment the national protocol requires

  Scenario Outline: Child is admitted to the programme matching their MUAC
    Given a registered child aged <age> months at my site
    When I screen the child with a MUAC of <muac> mm and oedema "<oedema>"
    Then the admission result is "<result>"

    Examples:
      | age | muac | oedema | result     |
      | 12  | 110  | no     | OTP        |
      | 24  | 120  | no     | TSFP       |
      | 24  | 130  | yes    | OTP        |
      | 24  | 130  | no     | refused    |
      | 3   | 100  | no     | refused    |
