Feature: Offline visits are synchronised safely
  As a site supervisor working without connectivity
  I want visits recorded on my tablet to upload once and only once
  So that ration records are never duplicated

  Scenario: Re-uploading the same batch does not duplicate visits
    Given a child in OTP treatment at my site
    And a tablet batch containing one visit event
    When the tablet uploads the batch twice
    Then the first upload reports "applied"
    And the second upload reports "duplicate"
    And exactly one visit is stored
