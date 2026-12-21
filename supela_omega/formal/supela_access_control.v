(* ========================================================================== *)
(* Supela-K3-Omega — Specification Formelle Coq (Controle d'Acces IAM OT &    *)
(* Isolation Multi-Niveaux Bell-LaPadula)                                     *)
(* Aucun Admitted : toutes les preuves sont completes et verifiees par Qed.   *)
(* ========================================================================== *)

From Coq Require Import Bool Arith.

Inductive Role : Type :=
  | Operator
  | Engineer
  | Auditor.

Inductive Action : Type :=
  | ReadTelemetry
  | WritePLC
  | AuditLogs.

Inductive Classification : Type :=
  | Unclassified
  | Confidential
  | Secret
  | TopSecret.

Inductive MlsOp : Type :=
  | MlsRead
  | MlsWrite.

Record AccessRequest : Type := mkRequest {
  req_has_mfa : bool;
  req_has_x509 : bool;
  req_shared_account : bool;
  req_role : Role;
  req_action : Action;
  req_in_window : bool
}.

Definition authorize (r : AccessRequest) : bool :=
  if req_shared_account r then false
  else if negb (req_has_mfa r && req_has_x509 r) then false
  else match req_action r with
       | ReadTelemetry => true
       | AuditLogs =>
           match req_role r with
           | Operator => false
           | Engineer => true
           | Auditor => true
           end
       | WritePLC =>
           match req_role r with
           | Engineer => req_in_window r
           | Operator => false
           | Auditor => false
           end
       end.

Definition class_rank (c : Classification) : nat :=
  match c with
  | Unclassified => 0
  | Confidential => 1
  | Secret => 2
  | TopSecret => 3
  end.

Definition mls_allowed (subj obj : Classification) (op : MlsOp) : bool :=
  match op with
  | MlsRead => Nat.leb (class_rank obj) (class_rank subj)
  | MlsWrite => Nat.leb (class_rank subj) (class_rank obj)
  end.

Theorem shared_account_always_denied :
  forall (r : AccessRequest),
    req_shared_account r = true ->
    authorize r = false.
Proof.
  intros r Hshared.
  unfold authorize.
  rewrite Hshared.
  reflexivity.
Qed.

Theorem mfa_and_x509_required :
  forall (r : AccessRequest),
    (req_has_mfa r = false \/ req_has_x509 r = false) ->
    authorize r = false.
Proof.
  intros r [Hmfa | Hx509]; unfold authorize;
    destruct (req_shared_account r); try reflexivity.
  - rewrite Hmfa. simpl. reflexivity.
  - rewrite Hx509. rewrite andb_false_r. simpl. reflexivity.
Qed.

Theorem write_plc_requires_engineer_and_window :
  forall (r : AccessRequest),
    req_action r = WritePLC ->
    authorize r = true ->
    req_role r = Engineer /\ req_in_window r = true.
Proof.
  intros r Hact Hauth.
  unfold authorize in Hauth.
  destruct (req_shared_account r); [discriminate |].
  destruct (req_has_mfa r && req_has_x509 r); [| discriminate].
  rewrite Hact in Hauth.
  destruct (req_role r); try discriminate.
  split; [reflexivity | exact Hauth].
Qed.

Theorem bell_lapadula_no_read_up :
  forall (subj obj : Classification),
    class_rank subj < class_rank obj ->
    mls_allowed subj obj MlsRead = false.
Proof.
  intros subj obj Hlt.
  unfold mls_allowed.
  apply Nat.leb_gt.
  exact Hlt.
Qed.

Theorem bell_lapadula_no_write_down :
  forall (subj obj : Classification),
    class_rank obj < class_rank subj ->
    mls_allowed subj obj MlsWrite = false.
Proof.
  intros subj obj Hlt.
  unfold mls_allowed.
  apply Nat.leb_gt.
  exact Hlt.
Qed.
